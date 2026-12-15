# Implementation Plan: http inspector core

**Spec**: [spec.md](./spec.md) | **Status**: Implemented

## Technical Context
- **Backend**: Python 3.11+ (tested on 3.15), mitmproxy 12 running in-process, Flask dashboard API, SQLite (WAL) via `store.py`.
- **Process model**: `backend.py` runs the proxy on the main asyncio loop and the dashboard in a thread; a watchdog exits when `INSPECTOR_PARENT_PID` dies.
- **Front end (v1)**: Vue 3 + Tailwind 4 + shadcn-vue in JavaScript, built with Vite into `web/dist`, served by Flask.
- **Platform**: Windows only (process lookup via `GetExtendedTcpTable`, WinINET system proxy, `certutil`).

## Structure
```text
backend.py      single-process launcher, dynamic ports, runtime.json, watchdog
capture.py      mitmproxy addon: persistence, rules, breakpoints, process attribution, TLS policy
dashboard.py    Flask API, request guard, system proxy, CA trust, composer, HAR
store.py        schema + migrations, settings, upsert
start.ps1       prerequisites, incremental build, start/stop/restart (reads runtime.json)
restart.bat     double-click shortcut for start.ps1 -Restart
web/            Vue UI (src/, shadcn-vue components in src/components/ui)
```

## Key Decisions
- One database shared by the addon and the API; rules and commands (breakpoint resume) flow through tables, so no IPC channel is needed.
- Bodies are stored decoded; search uses `LIKE` on blobs (fine to ~tens of thousands of rows).
- HTTPS decryption is off by default and scoped by process (see Constitution IV).
- Ports are chosen at startup with `SO_EXCLUSIVEADDRUSE` probing, because a normal Windows bind can succeed on a port another app already uses.

## Risks
- Process attribution is best effort (elevated processes may resolve to a PID only).
- Rule changes take up to 1 second to apply (addon caches rules).
