"""Shared SQLite storage for the proxy addon (capture.py) and the dashboard (dashboard.py)."""
import os, sqlite3, time

DB = os.environ.get('INSPECTOR_DB', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'captures.db'))

FLOW_COLUMNS = {
    'id': 'TEXT PRIMARY KEY', 'ts': 'REAL', 'method': 'TEXT', 'url': 'TEXT', 'status': 'INTEGER',
    'duration_ms': 'INTEGER', 'request_headers': 'TEXT', 'request_body': 'BLOB',
    'response_headers': 'TEXT', 'response_body': 'BLOB', 'error': 'TEXT', 'app': 'TEXT',
    # added in v2
    'process': 'TEXT', 'pid': 'INTEGER', 'host': 'TEXT', 'scheme': 'TEXT',
    'state': 'TEXT',            # pending | paused:request | paused:response | done | error
    'req_size': 'INTEGER', 'res_size': 'INTEGER', 'content_type': 'TEXT',
    'http_version': 'TEXT', 'remote_ip': 'TEXT', 'timing': 'TEXT', 'comment': 'TEXT',
    'rule': 'TEXT', 'truncated': 'INTEGER DEFAULT 0',
}

# HTTPS decryption is opt-in: it needs the mitmproxy CA trusted and otherwise makes every other app's TLS fail.
DEFAULT_SETTINGS = {'capture': '1', 'decrypt': '0', 'tls_exclude': '', 'decrypt_processes': '', 'ca_prompted': '0'}


def connect():
    con = sqlite3.connect(DB, timeout=10, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA journal_mode=WAL')
    ensure_schema(con)
    return con


def ensure_schema(con):
    cols = ', '.join(f'{k} {v}' for k, v in FLOW_COLUMNS.items())
    con.execute(f'CREATE TABLE IF NOT EXISTS flows ({cols})')
    existing = {r[1] for r in con.execute('PRAGMA table_info(flows)')}
    for name, decl in FLOW_COLUMNS.items():
        if name not in existing:
            con.execute(f'ALTER TABLE flows ADD COLUMN {name} {decl.replace("PRIMARY KEY", "")}')
    con.execute("UPDATE flows SET state='done' WHERE state IS NULL")
    con.execute('CREATE INDEX IF NOT EXISTS flows_ts ON flows(ts)')
    con.execute('CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)')
    con.execute('''CREATE TABLE IF NOT EXISTS rules (
        id INTEGER PRIMARY KEY AUTOINCREMENT, enabled INTEGER DEFAULT 1, name TEXT,
        match TEXT, match_type TEXT DEFAULT 'contains', method TEXT DEFAULT '',
        action TEXT, params TEXT DEFAULT '{}')''')
    con.execute('''CREATE TABLE IF NOT EXISTS commands (
        id INTEGER PRIMARY KEY AUTOINCREMENT, flow_id TEXT, action TEXT, payload TEXT, ts REAL)''')
    con.commit()


def get_settings(con):
    out = dict(DEFAULT_SETTINGS)
    out.update({r['key']: r['value'] for r in con.execute('SELECT key,value FROM settings')})
    return out


def set_setting(con, key, value):
    con.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                (key, str(value)))
    con.commit()


def upsert_flow(con, row: dict):
    cols = list(row)
    sql = (f'INSERT INTO flows({",".join(cols)}) VALUES({",".join("?" * len(cols))}) '
           f'ON CONFLICT(id) DO UPDATE SET ' + ','.join(f'{c}=excluded.{c}' for c in cols if c != 'id'))
    con.execute(sql, [row[c] for c in cols])
    con.commit()


def now():
    return time.time()
