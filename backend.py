"""Single-process backend: mitmproxy (in-process) + dashboard API + parent watchdog.

Used by the Electron app and start.ps1. Ports are dynamic: it prefers 8765 (dashboard) and 8080 (proxy) but
picks a free port when something else already uses them, then announces the result:
  * a stdout line   INSPECTOR_READY {"pid":..,"dashboard_port":..,"proxy_port":..}
  * runtime.json    next to the database (removed on exit)
Exits (and restores the Windows proxy) when its parent dies, so a closed window never leaves an orphan.
Usage: backend.py [--local proc1,proc2]
"""
import asyncio, ctypes, json, os, signal, socket, sys, threading, time

HERE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, 'frozen', False) else __file__))
sys.path.insert(0, HERE)


def port_free(port):
    """True if nothing is bound or listening on 127.0.0.1:port.
    SO_EXCLUSIVEADDRUSE matters on Windows: a plain bind can 'succeed' on a port another app already uses."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        s.bind(('127.0.0.1', port))
    except OSError:
        return False
    finally:
        s.close()
    try:
        socket.create_connection(('127.0.0.1', port), 0.2).close()
        return False                                       # something is listening
    except OSError:
        return True


def pick_port(preferred, avoid=()):
    if preferred and preferred not in avoid and port_free(preferred):
        return preferred
    for _ in range(50):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(('127.0.0.1', 0))
        p = s.getsockname()[1]
        s.close()
        if p not in avoid and port_free(p):
            return p
    raise RuntimeError('No free local port found')


def parent_alive(pid):
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x00100000, False, pid)            # SYNCHRONIZE
    if not h:
        return False
    try:
        return k32.WaitForSingleObject(h, 0) == 0x102      # WAIT_TIMEOUT => still running
    finally:
        k32.CloseHandle(h)


def main():
    import store
    import dashboard
    if '--restore-proxy' in sys.argv:                      # used by the desktop app after it kills this process
        dashboard.restore_proxy()
        return
    import capture
    from mitmproxy import options
    from mitmproxy.tools.dump import DumpMaster
    from werkzeug.serving import make_server

    runtime = os.environ.get('INSPECTOR_RUNTIME') or os.path.join(os.path.dirname(store.DB), 'runtime.json')
    local = sys.argv[sys.argv.index('--local') + 1] if '--local' in sys.argv else None

    if local:
        os.environ['INSPECTOR_LOCAL'] = local
    dash_port = pick_port(int(os.environ.get('INSPECTOR_PORT') or 8765))
    proxy_port = None if local else pick_port(int(os.environ.get('INSPECTOR_PROXY_PORT') or 8080), avoid=(dash_port,))
    os.environ['INSPECTOR_PORT'] = str(dash_port)
    os.environ['INSPECTOR_PROXY_PORT'] = str(proxy_port or 0)
    dashboard.configure(dash_port, proxy_port or 0)

    opts = options.Options()
    # addon-registered options (block_global, ...) can only be set once the master has loaded its addons
    extra = {'mode': ['local:' + local]} if local else {'listen_host': '127.0.0.1', 'listen_port': proxy_port}

    def shutdown(*_):
        dashboard.restore_proxy()
        try:
            os.remove(runtime)
        except OSError:
            pass
        os._exit(0)

    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, shutdown)
    parent = int(os.environ.get('INSPECTOR_PARENT_PID', '0') or 0)
    if parent:
        def watch():
            while parent_alive(parent):
                time.sleep(1)
            shutdown()
        threading.Thread(target=watch, daemon=True).start()

    dashboard.restore_proxy()                              # recover from a previous crash
    server = make_server('127.0.0.1', dash_port, dashboard.app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    info = {'pid': os.getpid(), 'dashboard_port': dash_port, 'proxy_port': proxy_port,
            'url': f'http://127.0.0.1:{dash_port}', 'started': time.time()}

    def announce():
        with open(runtime, 'w') as f:
            json.dump(info, f)
        print('INSPECTOR_READY ' + json.dumps(info), flush=True)

    async def run():
        master = DumpMaster(opts, with_termlog=True, with_dumper=False)
        master.options.update(block_global=True, **extra)
        master.addons.add(*capture.addons)
        async def when_listening():
            for _ in range(150):                           # up to ~15 s
                if local or not port_free(proxy_port):     # the proxy now holds its port
                    break
                await asyncio.sleep(0.1)
            announce()
        asyncio.create_task(when_listening())
        try:
            await master.run()
        finally:
            shutdown()

    asyncio.run(run())


if __name__ == '__main__':
    main()
