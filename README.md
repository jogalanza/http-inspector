# http inspector (Windows)

A local, Fiddler Everywhere–style HTTP/HTTPS inspector for the calls a DLL makes **through its host process**. mitmproxy does the capturing; a Vue 3 + Tailwind + shadcn-vue dashboard shows it.

## Run

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

`start.ps1` checks for Python 3.11+ (`py`) and Node 20+, creates `.venv`, installs Python and npm dependencies **only when they changed**, builds the UI **only when its sources changed**, starts the proxy and the dashboard and opens the browser. **Ports are dynamic:** it prefers 8080 (proxy) and 8765 (dashboard) but picks free ones if other apps use them; the real URL is printed and saved in `runtime.json`. Ctrl+C stops everything and restores your Windows proxy setting.

| Switch | Effect |
|---|---|
| `-SystemProxy` | Turn the Windows system proxy on at startup (restored on exit) |
| `-LocalCapture myhost.exe` | OS-level capture of just those processes, ignoring proxy settings (needs admin; **untested**) |
| `-NoBrowser` | Don't open the browser |
| `-Rebuild` | Force reinstall + rebuild |
| `-Dev` | Also run the Vite dev server with hot reload on :5173 |
| `restart.bat` | Double-click shortcut for `start.ps1 -Restart` |
| `-Restart` / `-Stop` | Restart or stop an instance that is already running (running `start.ps1` twice just opens the existing dashboard) |
| `-Restore` | Restore the system proxy saved by a previous run (use after a crash) and exit |

## Capturing your DLL's traffic

1. Open **Settings**, trust the CA (command provided), and flip **System proxy** on (top bar). .NET Framework, WinINET and browsers follow it — no app.config edits needed.
2. Run the host process of your DLL and make a call. Rows appear live, labelled with the **Process** that made them (read from the Windows TCP table; elevated processes may show as `PID n` only).
3. If a process ignores the system proxy, use `-LocalCapture` or set its proxy to `127.0.0.1:8080` explicitly.

## Features

- **Live traffic grid**: in-flight rows, process / host / type / size / time, filters, body search, multi-select, Delete key, autoscroll.
- **Inspector**: headers, pretty body, raw, query/form/cookies, hex, image preview, timing waterfall, comments. Compressed bodies (gzip/br/deflate) are decoded.
- **Composer & Replay**: build or replay a request; it goes through the proxy so it is captured and affected by rules.
- **Rules**: auto-responder, block, URL rewrite, delay, set request/response header, **breakpoints** on request or response (edit and resume/abort).
- **HTTPS**: decrypt toggle, per-host exclusions, visible TLS-failure / tunnel rows (shows when a client does not trust the CA or pins certificates).
- **Pause capture**, **HAR export/import**, **copy as cURL**, light/dark theme.

## Tracking features and tasks (Spec Kit)

Features and pending work are tracked with [Spec Kit](https://github.com/github/spec-kit) in `specs/`:

- `specs/001-http-inspector-core/` - what exists today, with each task marked done, **unverified**, or pending, plus a backlog of future enhancements.
- `specs/002-desktop-app-ui/` - the Electron desktop app and UI redesign (preview published, build pending approval).
- `.specify/memory/constitution.md` - the project's principles.

In Claude Code use `/speckit-specify`, `/speckit-plan`, `/speckit-tasks`, `/speckit-implement`, and `/speckit-converge` (appends remaining work to `tasks.md`). Update `tasks.md` checkboxes as work lands.

## Security notes

- Captures contain secrets and are stored unencrypted in `captures.db`. Clear them when done.
- Trust the mitmproxy CA **only on a dedicated test machine** and remove it afterwards (`certutil -user -delstore Root mitmproxy`). Never bypass certificate validation in application code.
- Proxy and dashboard bind to localhost only. The dashboard rejects requests with a foreign `Host`/`Origin` and requires an `X-Inspector` header on writes, so a web page cannot drive it.
- Captured bodies are never served as HTML/script by the dashboard.
- `X-Inspector-App: name` still overrides the Process label, but is now stripped before the request is forwarded.
- The system proxy is backed up to `system_proxy_backup.json` and restored on exit; if the app is killed hard, run `.\start.ps1 -Restore`.

## Not (yet) like Fiddler Everywhere

No WebSocket / gRPC frame inspection, no HTTP/3, no request diff or saved-composer collections, no team sharing, no cloud sync. Apps that pin certificates or use raw sockets can't be decrypted. Breakpoints use a 5-minute auto-resume.

## Status

Backend and UI were written and built in this repo; see the end of the session notes for what was actually exercised against live traffic.
