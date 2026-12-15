"""mitmproxy addon: persist captured HTTP flows, apply rules/breakpoints, attribute traffic to processes."""
import asyncio, ctypes, ctypes.wintypes as wt, json, os, re, socket, struct, sys, time, uuid
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import store
from mitmproxy import http, tls

BODY_CAP = 5 * 1024 * 1024          # bodies larger than this are stored truncated (flagged in the UI)
BREAKPOINT_TIMEOUT = 300            # a held request auto-resumes after this many seconds
APP_HEADER = 'X-Inspector-App'      # optional explicit tag; stripped before forwarding
COMPOSER_HEADER = 'X-Inspector-Composer'  # set by the dashboard's Composer; stripped before forwarding


# ---------------------------------------------------------------- process attribution (Windows)
def _tcp_rows():
    ip = ctypes.windll.iphlpapi
    size = wt.DWORD(0)
    ip.GetExtendedTcpTable(None, ctypes.byref(size), False, 2, 5, 0)      # AF_INET, TCP_TABLE_OWNER_PID_ALL
    buf = ctypes.create_string_buffer(size.value)
    if ip.GetExtendedTcpTable(buf, ctypes.byref(size), False, 2, 5, 0) != 0:
        return
    n = struct.unpack_from('<I', buf, 0)[0]
    for i in range(n):
        _state, laddr, lport, _raddr, rport, pid = struct.unpack_from('<6I', buf, 4 + i * 24)
        yield laddr, socket.ntohs(lport & 0xFFFF), socket.ntohs(rport & 0xFFFF), pid


def _process_name(pid):
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x1000, False, pid)           # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wt.DWORD(1024)
        if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value)
    finally:
        k32.CloseHandle(h)
    return None


def lookup_process(peer):
    """Map the client side of a proxy connection (ip, port) to (process name, pid)."""
    if os.name != 'nt' or not peer:
        return None, None
    ip, port = peer[0], peer[1]
    try:
        want = struct.unpack('<I', socket.inet_aton(ip))[0]
    except OSError:
        want = None                                    # IPv6 peer: match on port only
    own = os.getpid()
    try:
        for laddr, lport, _rport, pid in _tcp_rows():
            if lport == port and pid != own and (want is None or laddr == want):
                return (_process_name(pid) or f'PID {pid}'), pid
    except Exception:
        pass
    return None, None


# ---------------------------------------------------------------- helpers
def hdrs_json(h):
    return json.dumps([[k, v] for k, v in h.items(multi=True)])


def cap(b):
    if b is None:
        return b'', 0
    return (b[:BODY_CAP], 1) if len(b) > BODY_CAP else (b, 0)


def body_of(msg):
    try:
        return msg.get_content(strict=False) or b''
    except Exception:
        return msg.raw_content or b''


def timing(flow):
    c, s, rq, rs = flow.client_conn, flow.server_conn, flow.request, flow.response
    t = {
        'client_connected': c.timestamp_start, 'client_tls': c.timestamp_tls_setup,
        'server_connect_start': s.timestamp_start, 'server_tcp': s.timestamp_tcp_setup,
        'server_tls': s.timestamp_tls_setup,
        'request_start': rq.timestamp_start, 'request_end': rq.timestamp_end,
        'response_start': rs.timestamp_start if rs else None, 'response_end': rs.timestamp_end if rs else None,
    }
    return json.dumps(t)


class Capture:
    def __init__(self):
        self.con = store.connect()
        self._settings, self._settings_at = dict(store.DEFAULT_SETTINGS), 0
        self._rules, self._rules_at = [], 0
        self._procs = {}

    # ---- cached configuration (edited from the dashboard through the DB)
    def settings(self):
        if time.time() - self._settings_at > 1:
            self._settings, self._settings_at = store.get_settings(self.con), time.time()
        return self._settings

    def rules(self):
        if time.time() - self._rules_at > 1:
            self._rules = [dict(r) for r in self.con.execute('SELECT * FROM rules WHERE enabled=1 ORDER BY id')]
            for r in self._rules:
                try:
                    r['p'] = json.loads(r['params'] or '{}')
                except ValueError:
                    r['p'] = {}
            self._rules_at = time.time()
        return self._rules

    def matching(self, flow, *actions):
        url = flow.request.pretty_url
        for r in self.rules():
            if r['action'] not in actions:
                continue
            if r['method'] and r['method'].upper() != flow.request.method:
                continue
            try:
                if r['match_type'] == 'regex':
                    ok = re.search(r['match'], url, re.I) is not None
                else:
                    ok = r['match'].lower() in url.lower()
            except re.error:
                ok = False
            if ok:
                yield r

    # ---- persistence
    def save(self, flow, state):
        if self.settings().get('capture') == '0':
            return
        req, res = flow.request, flow.response
        own = {int(os.environ.get('INSPECTOR_PROXY_PORT') or 8080), int(os.environ.get('INSPECTOR_PORT') or 8765)}
        if req.port in own and req.pretty_host in ('127.0.0.1', 'localhost', '::1'):
            return          # requests aimed at the inspector itself (stray local pollers) are noise
        rb, rt = cap(body_of(req))
        sb, st = cap(body_of(res)) if res else (b'', 0)
        cid = flow.client_conn.id
        if cid not in self._procs:
            self._procs[cid] = lookup_process(flow.client_conn.peername)
            if len(self._procs) > 5000:
                self._procs.clear()
        proc, pid = self._procs[cid]
        if flow.metadata.get('inspector_composer'):
            proc, pid = 'Composer', None
        tag = flow.metadata.get('inspector_app')
        end = res.timestamp_end if res else None
        row = {
            'id': flow.id, 'ts': req.timestamp_start or time.time(), 'method': req.method, 'url': req.pretty_url,
            'status': res.status_code if res else None,
            'duration_ms': round((end - req.timestamp_start) * 1000) if end and req.timestamp_start else None,
            'request_headers': hdrs_json(req.headers), 'request_body': rb,
            'response_headers': hdrs_json(res.headers) if res else '[]', 'response_body': sb,
            'error': str(flow.error) if flow.error else None,
            'app': tag or proc or 'Unattributed', 'process': proc, 'pid': pid,
            'host': req.pretty_host, 'scheme': req.scheme, 'state': state,
            'req_size': len(req.raw_content or b''), 'res_size': len(res.raw_content or b'') if res else None,
            'content_type': (res.headers.get('content-type', '') if res else '').split(';')[0].strip().lower(),
            'http_version': (res.http_version if res else req.http_version),
            'remote_ip': (flow.server_conn.peername[0] if flow.server_conn.peername else None),
            'timing': timing(flow), 'truncated': int(rt or st),
            'rule': flow.metadata.get('inspector_rule'),
        }
        store.upsert_flow(self.con, row)

    # ---- breakpoints
    async def hold(self, flow, stage):
        self.save(flow, 'paused:' + stage)
        deadline = time.time() + BREAKPOINT_TIMEOUT
        while time.time() < deadline:
            cmd = self.con.execute('SELECT * FROM commands WHERE flow_id=? ORDER BY id LIMIT 1', (flow.id,)).fetchone()
            if cmd:
                self.con.execute('DELETE FROM commands WHERE flow_id=?', (flow.id,))
                self.con.commit()
                if cmd['action'] == 'abort':
                    flow.kill()
                    return False
                self.apply_edits(flow, stage, json.loads(cmd['payload'] or '{}'))
                return True
            await asyncio.sleep(0.25)
        return True

    @staticmethod
    def apply_edits(flow, stage, e):
        msg = flow.request if stage == 'request' else flow.response
        if stage == 'request':
            if e.get('method'):
                msg.method = e['method']
            if e.get('url'):
                msg.url = e['url']
        elif e.get('status'):
            msg.status_code = int(e['status'])
        if isinstance(e.get('headers'), list):
            msg.headers = http.Headers([(str(k).encode(), str(v).encode()) for k, v in e['headers'] if k])
        if 'body' in e and e['body'] is not None:
            msg.set_content(e['body'].encode('utf-8'))

    # ---- mitmproxy hooks
    async def request(self, flow: http.HTTPFlow):
        req = flow.request
        if req.headers.get(APP_HEADER) is not None:
            flow.metadata['inspector_app'] = req.headers.pop(APP_HEADER)
        if req.headers.get(COMPOSER_HEADER) is not None:
            del req.headers[COMPOSER_HEADER]
            flow.metadata['inspector_composer'] = True
        applied = []
        for r in self.matching(flow, 'set_request_header', 'rewrite', 'delay', 'block', 'respond', 'breakpoint_request'):
            a, p = r['action'], r['p']
            applied.append(r['name'] or a)
            if a == 'set_request_header' and p.get('name'):
                req.headers[p['name']] = p.get('value', '')
            elif a == 'rewrite' and p.get('to'):
                req.url = p['to']
            elif a == 'delay':
                await asyncio.sleep(max(0, min(int(p.get('ms', 0)), 60000)) / 1000)
            elif a == 'block':
                flow.metadata['inspector_rule'] = ', '.join(applied)
                flow.response = http.Response.make(int(p.get('status', 403)), b'Blocked by http inspector rule',
                                                   {'Content-Type': 'text/plain'})
                self.save(flow, 'done')
                return
            elif a == 'respond':
                flow.metadata['inspector_rule'] = ', '.join(applied)
                hdrs = {h['name']: h['value'] for h in p.get('headers', []) if h.get('name')} or \
                       {'Content-Type': p.get('content_type', 'application/json')}
                flow.response = http.Response.make(int(p.get('status', 200)), (p.get('body') or '').encode('utf-8'), hdrs)
                return                                  # saved by the response hook
        flow.metadata['inspector_rule'] = ', '.join(applied) or None
        self.save(flow, 'pending')
        if any(True for _ in self.matching(flow, 'breakpoint_request')):
            if not await self.hold(flow, 'request'):
                return
        self.save(flow, 'pending')

    async def response(self, flow: http.HTTPFlow):
        res = flow.response
        applied = [flow.metadata.get('inspector_rule')] if flow.metadata.get('inspector_rule') else []
        for r in self.matching(flow, 'set_response_header', 'breakpoint_response'):
            applied.append(r['name'] or r['action'])
            if r['action'] == 'set_response_header' and r['p'].get('name'):
                res.headers[r['p']['name']] = r['p'].get('value', '')
        flow.metadata['inspector_rule'] = ', '.join(applied) or None
        if any(True for _ in self.matching(flow, 'breakpoint_response')):
            if not await self.hold(flow, 'response'):
                return
        self.save(flow, 'done')

    def error(self, flow: http.HTTPFlow):
        self.save(flow, 'error')

    def tls_clienthello(self, data: tls.ClientHelloData):
        s = self.settings()
        sni = (data.client_hello.sni or '').lower()
        skip = [x.strip().lower() for x in (s.get('tls_exclude') or '').replace(',', '\n').splitlines() if x.strip()]
        only = [x.strip().lower().removesuffix('.exe') for x in (s.get('decrypt_processes') or '').replace(',', '\n').splitlines() if x.strip()]
        peer = data.context.client.peername
        note = None
        if s.get('decrypt') == '0':
            note = 'Tunnel (not decrypted)'
        elif sni and any(x in sni for x in skip):
            note = 'Tunnel (host excluded)'
        elif only:
            proc, _pid = lookup_process(peer)
            if (proc or '').lower().removesuffix('.exe') not in only:
                note = 'Tunnel (process not selected)'
        if note:
            data.ignore_connection = True
            self.tunnel(sni, note, peer)

    def tls_failed_client(self, data: tls.TlsData):
        self.tunnel(data.conn.sni or '', f'TLS handshake failed: {data.conn.error or "client closed"}'
                    f' - the client probably does not trust the mitmproxy CA, or pins certificates',
                    data.conn.peername)

    def tunnel(self, host, note, peer):
        if self.settings().get('capture') == '0':
            return
        proc, pid = lookup_process(peer)
        store.upsert_flow(self.con, {
            'id': str(uuid.uuid4()), 'ts': time.time(), 'method': 'CONNECT', 'url': f'https://{host or "unknown"}:443',
            'status': None, 'request_headers': '[]', 'response_headers': '[]', 'error': note,
            'app': proc or 'Unattributed', 'process': proc, 'pid': pid, 'host': host or 'unknown',
            'scheme': 'https', 'state': 'tunnel' if 'Tunnel' in note else 'error'})


addons = [Capture()]
