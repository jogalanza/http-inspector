"""Local dashboard API + static host for the Vue UI (web/dist). Localhost only."""
import atexit, base64, json, os, signal, socket, ssl, sys, time, urllib.error, urllib.request, uuid
from urllib.parse import urlsplit
from flask import Flask, Response, abort, jsonify, request, send_from_directory

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import store

HERE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, 'frozen', False) else __file__))
DIST = os.environ.get('INSPECTOR_UI_DIR') or os.path.join(HERE, 'web', 'dist')
# Preferred ports; backend.py falls back to free ones and calls configure() with the real values.
PORT = int(os.environ.get('INSPECTOR_PORT') or 8765)
PROXY_PORT = int(os.environ.get('INSPECTOR_PROXY_PORT') or 8080)
PROXY = f'127.0.0.1:{PROXY_PORT}'
BACKUP = os.path.join(os.path.dirname(store.DB), 'system_proxy_backup.json')   # next to the database: the install folder may be read-only
CA_PEM = os.path.join(os.path.expanduser('~'), '.mitmproxy', 'mitmproxy-ca-cert.pem')
ALLOWED_HOSTS = {f'127.0.0.1:{PORT}', f'localhost:{PORT}'}


def configure(port, proxy_port):
    """Apply the ports actually chosen at startup (the preferred ones may have been busy)."""
    global PORT, PROXY_PORT, PROXY
    PORT, PROXY_PORT = port, proxy_port
    PROXY = f'127.0.0.1:{proxy_port}'
    ALLOWED_HOSTS.clear()
    ALLOWED_HOSTS.update({f'127.0.0.1:{port}', f'localhost:{port}'})

app = Flask(__name__, static_folder=None)


def db():
    return store.connect()


# ---------------------------------------------------------------- request guard (DNS-rebinding / CSRF)
@app.before_request
def guard():
    if request.host not in ALLOWED_HOSTS:
        abort(403)
    if request.method not in ('GET', 'HEAD'):
        origin = request.headers.get('Origin')
        if (origin and urlsplit(origin).netloc not in ALLOWED_HOSTS) or request.headers.get('X-Inspector') != '1':
            abort(403)


@app.after_request
def headers(resp):
    resp.headers['X-Content-Type-Options'] = 'nosniff'
    resp.headers['Cache-Control'] = 'no-store'
    return resp


# ---------------------------------------------------------------- system proxy (WinINET), restored on exit
def _winreg():
    import winreg
    return winreg, winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Internet Settings',
                                  0, winreg.KEY_READ | winreg.KEY_SET_VALUE)


def _reg_get(name, default):
    winreg, k = _winreg()
    try:
        return winreg.QueryValueEx(k, name)[0]
    except FileNotFoundError:
        return default
    finally:
        winreg.CloseKey(k)


def _notify():
    import ctypes
    w = ctypes.windll.wininet
    w.InternetSetOptionW(0, 39, None, 0)    # SETTINGS_CHANGED
    w.InternetSetOptionW(0, 37, None, 0)    # REFRESH


def system_proxy_state():
    if os.name != 'nt':
        return {'supported': False, 'enabled': False}
    on = bool(_reg_get('ProxyEnable', 0)) and PROXY in str(_reg_get('ProxyServer', ''))
    return {'supported': True, 'enabled': on, 'current': str(_reg_get('ProxyServer', '')) if _reg_get('ProxyEnable', 0) else ''}


def set_system_proxy(enable):
    winreg, k = _winreg()
    try:
        if enable:
            if not os.path.exists(BACKUP):                       # never overwrite the real original
                json.dump({'ProxyEnable': _reg_get('ProxyEnable', 0), 'ProxyServer': _reg_get('ProxyServer', ''),
                           'ProxyOverride': _reg_get('ProxyOverride', '')}, open(BACKUP, 'w'))
            winreg.SetValueEx(k, 'ProxyServer', 0, winreg.REG_SZ, PROXY)
            winreg.SetValueEx(k, 'ProxyOverride', 0, winreg.REG_SZ, '<local>')
            winreg.SetValueEx(k, 'ProxyEnable', 0, winreg.REG_DWORD, 1)
        elif os.path.exists(BACKUP):
            b = json.load(open(BACKUP))
            winreg.SetValueEx(k, 'ProxyEnable', 0, winreg.REG_DWORD, int(b['ProxyEnable']))
            winreg.SetValueEx(k, 'ProxyServer', 0, winreg.REG_SZ, b['ProxyServer'])
            winreg.SetValueEx(k, 'ProxyOverride', 0, winreg.REG_SZ, b['ProxyOverride'])
            os.remove(BACKUP)
        else:
            winreg.SetValueEx(k, 'ProxyEnable', 0, winreg.REG_DWORD, 0)
    finally:
        winreg.CloseKey(k)
    _notify()


def _dead_loopback_proxy():
    """True when Windows points at a 127.0.0.1:<port> proxy that nothing is listening on (a leftover of ours)."""
    if not _reg_get('ProxyEnable', 0):
        return False
    server = str(_reg_get('ProxyServer', '')).strip()
    host, _, port = server.rpartition(':')
    if host not in ('127.0.0.1', 'localhost') or not port.isdigit():
        return False                                   # not a plain loopback proxy: someone else's, leave it
    try:
        socket.create_connection(('127.0.0.1', int(port)), 0.3).close()
        return False                                   # something is serving it
    except OSError:
        return True


def restore_proxy():
    try:
        if os.name != 'nt':
            return
        if os.path.exists(BACKUP) or _dead_loopback_proxy():   # no backup (lost/crashed): still don't leave a dead proxy on
            set_system_proxy(False)
    except Exception:
        pass


def proxy_running():
    if os.environ.get('INSPECTOR_LOCAL'):
        return True                                    # app-capture mode has no listening port
    try:
        socket.create_connection(('127.0.0.1', PROXY_PORT), 0.3).close()
        return True
    except OSError:
        return False


# ---------------------------------------------------------------- CA trust (current user's Root store)
import subprocess
_ca_cache = {'at': 0, 'trusted': False}
_NOWIN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def _certutil(*args, timeout=30):
    return subprocess.run(['certutil', '-user', *args], capture_output=True, text=True, timeout=timeout, creationflags=_NOWIN)


def ca_trusted(force=False):
    if os.name != 'nt' or not os.path.exists(CA_PEM):
        return False
    if force or time.time() - _ca_cache['at'] > 10:
        try:
            _ca_cache['trusted'] = _certutil('-store', 'Root', 'mitmproxy').returncode == 0
        except Exception:
            _ca_cache['trusted'] = False
        _ca_cache['at'] = time.time()
    return _ca_cache['trusted']


@app.post('/api/ca/trust')
def ca_trust():
    """Adds the CA to the current user's Trusted Root store. Windows shows its own confirmation prompt."""
    cer = CA_PEM[:-4] + '.cer'
    if not os.path.exists(cer):
        return jsonify(error='CA not generated yet - wait a few seconds after start'), 404
    try:
        r = _certutil('-addstore', 'Root', cer, timeout=180)
    except subprocess.TimeoutExpired:
        return jsonify(error='Timed out waiting for the Windows confirmation prompt'), 408
    ok = ca_trusted(force=True)
    if not ok:
        return jsonify(error='Windows did not add the certificate (prompt declined?). ' + (r.stdout or '').strip()[-200:]), 400
    return status()


@app.post('/api/ca/untrust')
def ca_untrust():
    try:
        _certutil('-delstore', 'Root', 'mitmproxy', timeout=60)
    except subprocess.TimeoutExpired:
        return jsonify(error='Timed out'), 408
    ca_trusted(force=True)
    return status()


# ---------------------------------------------------------------- helpers
SUMMARY = ('rowid AS seq,id,ts,method,url,status,duration_ms,app,process,pid,host,scheme,state,req_size,res_size,'
           'content_type,http_version,comment,rule,error,truncated')


def like(s):
    return '%' + s.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'


def text(b):
    return (b or b'').decode('utf-8', 'replace')


def full(row):
    o = dict(row)
    o['seq'] = row['rowid'] if 'rowid' in row.keys() else None
    for f in ('request_headers', 'response_headers'):
        o[f] = json.loads(o[f] or '[]')
    o['timing'] = json.loads(o['timing']) if o.get('timing') else {}
    for f in ('request_body', 'response_body'):
        b = o[f] or b''
        o[f + '_size'] = len(b)
        o[f] = text(b[:524288])
        o[f + '_cut'] = len(b) > 524288
    return o


@app.get('/api/flows')
def flows():
    q = request.args.get('q', '')[:300]
    sql, args = f'SELECT {SUMMARY} FROM flows', []
    if q:
        sql += (" WHERE url LIKE ? ESCAPE '\\' OR method LIKE ? ESCAPE '\\' OR app LIKE ? ESCAPE '\\' OR comment LIKE ? ESCAPE '\\'"
                " OR CAST(status AS TEXT) LIKE ? ESCAPE '\\' OR CAST(request_body AS TEXT) LIKE ? ESCAPE '\\'"
                " OR CAST(response_body AS TEXT) LIKE ? ESCAPE '\\'")
        args = [like(q)] * 7
    with db() as con:
        rows = con.execute(sql + ' ORDER BY rowid DESC LIMIT 5000', args).fetchall()
    return jsonify([dict(r) for r in reversed(rows)])


@app.get('/api/flows/<fid>')
def detail(fid):
    with db() as con:
        row = con.execute('SELECT rowid,* FROM flows WHERE id=?', (fid,)).fetchone()
    if not row:
        return jsonify(error='Not found'), 404
    return jsonify(full(row))


@app.get('/api/flows/<fid>/body/<which>')
def body(fid, which):
    """Raw captured body. Never served with an executable/HTML type: captured content is untrusted."""
    col = {'req': 'request_body', 'res': 'response_body'}.get(which) or abort(404)
    with db() as con:
        row = con.execute(f'SELECT {col} FROM flows WHERE id=?', (fid,)).fetchone()
    if not row:
        abort(404)
    b = row[0] or b''
    ctype = 'application/octet-stream'
    for magic, t in ((b'\x89PNG', 'image/png'), (b'\xff\xd8\xff', 'image/jpeg'), (b'GIF8', 'image/gif'),
                     (b'BM', 'image/bmp'), (b'RIFF', 'image/webp')):
        if b.startswith(magic) and request.args.get('as') == 'image':
            ctype = t
    r = Response(b, mimetype=ctype)
    r.headers['Content-Security-Policy'] = 'sandbox'
    if request.args.get('download'):
        r.headers['Content-Disposition'] = 'attachment; filename="body.bin"'
    return r


@app.delete('/api/flows')
def clear():
    with db() as con:
        con.execute('DELETE FROM flows')
        con.commit()
    return jsonify(ok=True)


@app.post('/api/flows/delete')
def delete_some():
    ids = (request.get_json(silent=True) or {}).get('ids', [])
    with db() as con:
        con.executemany('DELETE FROM flows WHERE id=?', [(i,) for i in ids])
        con.commit()
    return jsonify(ok=True)


@app.patch('/api/flows/<fid>')
def patch(fid):
    with db() as con:
        con.execute('UPDATE flows SET comment=? WHERE id=?', ((request.get_json(silent=True) or {}).get('comment', '')[:500], fid))
        con.commit()
    return jsonify(ok=True)


# ---------------------------------------------------------------- settings / status
@app.get('/api/status')
def status():
    with db() as con:
        s = store.get_settings(con)
        n = con.execute('SELECT COUNT(*) FROM flows').fetchone()[0]
    return jsonify(settings=s, system_proxy=system_proxy_state(), proxy_running=proxy_running(), proxy=PROXY, local=os.environ.get('INSPECTOR_LOCAL', ''), dashboard_port=PORT,
                   ca_exists=os.path.exists(CA_PEM), ca_trusted=ca_trusted(), flows=n)


@app.post('/api/settings')
def settings():
    data = request.get_json(silent=True) or {}
    with db() as con:
        for k in store.DEFAULT_SETTINGS:
            if k in data:
                store.set_setting(con, k, '1' if data[k] is True else '0' if data[k] is False else str(data[k])[:4000])
    return status()


@app.post('/api/shutdown')
def shutdown_api():
    """Lets the desktop app stop an elevated engine it cannot kill itself. Restores the Windows proxy first."""
    import threading
    def bye():
        time.sleep(0.3)
        restore_proxy()
        try:
            os.remove(os.environ.get('INSPECTOR_RUNTIME') or os.path.join(os.path.dirname(store.DB), 'runtime.json'))
        except OSError:
            pass
        os._exit(0)
    threading.Thread(target=bye, daemon=True).start()
    return jsonify(ok=True)


@app.post('/api/system-proxy')
def system_proxy():
    if os.name != 'nt':
        return jsonify(error='Windows only'), 400
    set_system_proxy(bool((request.get_json(silent=True) or {}).get('enabled')))
    return status()


@app.get('/api/ca.pem')
def ca():
    if not os.path.exists(CA_PEM):
        return jsonify(error='CA not generated yet - start the proxy once'), 404
    return Response(open(CA_PEM, 'rb').read(), mimetype='application/x-pem-file',
                    headers={'Content-Disposition': 'attachment; filename="mitmproxy-ca-cert.pem"'})


# ---------------------------------------------------------------- rules + breakpoints
RULE_ACTIONS = {'respond', 'block', 'rewrite', 'delay', 'set_request_header', 'set_response_header',
                'breakpoint_request', 'breakpoint_response'}


def rule_in(d):
    if d.get('action') not in RULE_ACTIONS or not str(d.get('match', '')).strip():
        abort(400)
    if d.get('match_type') == 'regex':
        import re
        try:
            re.compile(d['match'])
        except re.error:
            abort(400)
    return (int(bool(d.get('enabled', True))), str(d.get('name', ''))[:100], d['match'], d.get('match_type', 'contains'),
            str(d.get('method', '')).upper(), d['action'], json.dumps(d.get('params') or {}))


@app.get('/api/rules')
def rules_list():
    with db() as con:
        return jsonify([{**dict(r), 'params': json.loads(r['params'] or '{}')} for r in con.execute('SELECT * FROM rules ORDER BY id')])


@app.post('/api/rules')
def rules_add():
    with db() as con:
        con.execute('INSERT INTO rules(enabled,name,match,match_type,method,action,params) VALUES(?,?,?,?,?,?,?)', rule_in(request.get_json(silent=True) or {}))
        con.commit()
    return rules_list()


@app.put('/api/rules/<int:rid>')
def rules_put(rid):
    with db() as con:
        con.execute('UPDATE rules SET enabled=?,name=?,match=?,match_type=?,method=?,action=?,params=? WHERE id=?',
                    rule_in(request.get_json(silent=True) or {}) + (rid,))
        con.commit()
    return rules_list()


@app.delete('/api/rules/<int:rid>')
def rules_del(rid):
    with db() as con:
        con.execute('DELETE FROM rules WHERE id=?', (rid,))
        con.commit()
    return rules_list()


@app.post('/api/flows/<fid>/resume')
def resume(fid):
    d = request.get_json(silent=True) or {}
    with db() as con:
        con.execute('INSERT INTO commands(flow_id,action,payload,ts) VALUES(?,?,?,?)',
                    (fid, 'abort' if d.get('abort') else 'resume', json.dumps(d.get('edits') or {}), time.time()))
        con.commit()
    return jsonify(ok=True)


# ---------------------------------------------------------------- composer / replay
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


@app.post('/api/compose')
def compose():
    d = request.get_json(silent=True) or {}
    url, method = str(d.get('url', '')), str(d.get('method', 'GET')).upper()
    if urlsplit(url).scheme not in ('http', 'https') or not urlsplit(url).netloc:
        return jsonify(error='URL must be absolute http(s)'), 400
    if not proxy_running():
        return jsonify(error='Proxy is not running on ' + PROXY), 503
    ctx = ssl.create_default_context(cafile=CA_PEM) if os.path.exists(CA_PEM) else ssl.create_default_context()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({'http': 'http://' + PROXY, 'https': 'http://' + PROXY}),
                                         urllib.request.HTTPSHandler(context=ctx), NoRedirect)
    body = (d.get('body') or '').encode('utf-8') or None
    req = urllib.request.Request(url, data=body, method=method)
    for k, v in d.get('headers') or []:
        if k and k.lower() not in ('host', 'content-length', 'connection'):
            req.add_header(k, v)
    req.add_header('X-Inspector-Composer', '1')
    try:
        resp = opener.open(req, timeout=60)
    except urllib.error.HTTPError as e:
        resp = e
    except Exception as e:
        return jsonify(error=f'{type(e).__name__}: {e}'), 502
    return jsonify(status=resp.status if hasattr(resp, 'status') else resp.code)


# ---------------------------------------------------------------- HAR export / import
@app.get('/api/export.har')
def export_har():
    ids = [i for i in request.args.get('ids', '').split(',') if i]
    with db() as con:
        rows = con.execute('SELECT * FROM flows WHERE method!="CONNECT"' + (f' AND id IN ({",".join("?" * len(ids))})' if ids else '') + ' ORDER BY rowid', ids).fetchall()
    entries = []
    for r in rows:
        rh, sh = json.loads(r['request_headers'] or '[]'), json.loads(r['response_headers'] or '[]')
        qs = [{'name': k, 'value': v} for k, v in __import__('urllib.parse').parse.parse_qsl(urlsplit(r['url']).query)]
        ct = next((v for k, v in sh if k.lower() == 'content-type'), '')
        rb, sb = r['request_body'] or b'', r['response_body'] or b''
        try:
            stext, enc = sb.decode('utf-8'), None
        except UnicodeDecodeError:
            stext, enc = base64.b64encode(sb).decode(), 'base64'
        content = {'size': len(sb), 'mimeType': ct, 'text': stext}
        if enc:
            content['encoding'] = enc
        entries.append({
            'startedDateTime': time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime(r['ts'])) + f'.{int(r["ts"] % 1 * 1000):03d}Z',
            'time': r['duration_ms'] or 0, '_process': r['process'], '_id': r['id'],
            'request': {'method': r['method'], 'url': r['url'], 'httpVersion': r['http_version'] or 'HTTP/1.1', 'cookies': [],
                        'headers': [{'name': k, 'value': v} for k, v in rh], 'queryString': qs, 'headersSize': -1, 'bodySize': len(rb),
                        **({'postData': {'mimeType': next((v for k, v in rh if k.lower() == 'content-type'), ''), 'text': text(rb)}} if rb else {})},
            'response': {'status': r['status'] or 0, 'statusText': '', 'httpVersion': r['http_version'] or 'HTTP/1.1', 'cookies': [],
                         'headers': [{'name': k, 'value': v} for k, v in sh], 'content': content, 'redirectURL': '', 'headersSize': -1, 'bodySize': len(sb)},
            'cache': {}, 'timings': {'send': 0, 'wait': r['duration_ms'] or 0, 'receive': 0}})
    har = {'log': {'version': '1.2', 'creator': {'name': 'http inspector', 'version': '2'}, 'entries': entries}}
    return Response(json.dumps(har), mimetype='application/json', headers={'Content-Disposition': 'attachment; filename="session.har"'})


@app.post('/api/import')
def import_har():
    try:
        entries = request.get_json(force=True)['log']['entries']
    except Exception:
        return jsonify(error='Not a HAR file'), 400
    n = 0
    with db() as con:
        for e in entries[:20000]:
            q, s = e['request'], e['response']
            sb = s.get('content', {}).get('text', '') or ''
            if s.get('content', {}).get('encoding') == 'base64':
                sb = base64.b64decode(sb)
            else:
                sb = sb.encode()
            u = urlsplit(q['url'])
            try:
                ts = time.mktime(time.strptime(e['startedDateTime'][:19], '%Y-%m-%dT%H:%M:%S')) - time.timezone
            except Exception:
                ts = time.time()
            store.upsert_flow(con, {
                'id': str(uuid.uuid4()), 'ts': ts, 'method': q['method'], 'url': q['url'], 'status': s.get('status') or None,
                'duration_ms': round(e.get('time') or 0), 'request_headers': json.dumps([[h['name'], h['value']] for h in q.get('headers', [])]),
                'request_body': (q.get('postData', {}).get('text') or '').encode(),
                'response_headers': json.dumps([[h['name'], h['value']] for h in s.get('headers', [])]), 'response_body': sb,
                'app': e.get('_process') or 'Imported', 'process': e.get('_process') or 'Imported', 'host': u.hostname, 'scheme': u.scheme,
                'state': 'done', 'req_size': q.get('bodySize', 0) if q.get('bodySize', 0) > 0 else 0, 'res_size': len(sb),
                'content_type': (s.get('content', {}).get('mimeType') or '').split(';')[0].lower(), 'http_version': q.get('httpVersion')})
            n += 1
    return jsonify(imported=n)


# ---------------------------------------------------------------- static UI
@app.get('/', defaults={'path': ''})
@app.get('/<path:path>')
def ui(path):
    if not os.path.exists(os.path.join(DIST, 'index.html')):
        return Response('UI not built. Run: cd web && npm install && npm run build  (start.ps1 does this automatically)', 503)
    full_path = os.path.join(DIST, path)
    if path and os.path.isfile(full_path):
        return send_from_directory(DIST, path)
    return send_from_directory(DIST, 'index.html')


if __name__ == '__main__':
    if '--restore-proxy' in sys.argv:                  # used by start.ps1 -Restore / cleanup
        restore_proxy()
        sys.exit(0)
    with db():
        pass
    restore_proxy()                                    # recover from a previous crash that left our proxy enabled
    atexit.register(restore_proxy)
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: (restore_proxy(), os._exit(0)))
    app.run(host='127.0.0.1', port=PORT, debug=False, threaded=True)
