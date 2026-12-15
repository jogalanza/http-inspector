# http inspector Constitution

## Core Principles

### I. Local and private by default
The proxy and dashboard bind to `127.0.0.1` only and reject foreign `Host`/`Origin` headers. Nothing is sent off the machine. Captured traffic is sensitive: it is stored unencrypted in `captures.db`, so every feature must make it easy to clear, and exports must be explicit user actions.

### II. Leave the machine as we found it
Anything the app changes outside its own folder (Windows system proxy, trusted certificate, processes) must be reversible and restored on every exit path: normal quit, Ctrl+C, parent death and crash recovery. Backend processes never outlive their launcher. Trusting a certificate or changing system settings is always an explicit, user-initiated action.

### III. Ports are never assumed
Preferred ports (dashboard 8765, proxy 8080) fall back to free ones. Code must read the real ports from `runtime.json`, the `INSPECTOR_READY` line or `/api/status`, never from constants.

### IV. Safe defaults, guided setup
HTTPS decryption is opt-in and scoped to chosen processes, so other apps never break. A first-run checklist explains each step in plain language. Errors say what went wrong and how to fix it.

### V. Verified means exercised
A task is only marked verified when it was run against real or realistic traffic. Code that was written but not exercised stays flagged "unverified" in the specs until it is.

### VI. Plain JavaScript front end
The UI is Vue 3 + Tailwind + shadcn-vue written in JavaScript (no TypeScript). The backend is Python (mitmproxy + Flask). The Windows desktop shell is Electron.

### VII. Simplicity
One backend process, one SQLite database, one UI. Prefer extending existing pieces over adding services. YAGNI applies to speculative features: they belong in the backlog, not the code.

## Security Constraints
- Captured bodies are never served with an executable or HTML content type.
- State-changing API calls require the `X-Inspector` header.
- Secrets in captures are the user's responsibility to clear; documentation must say so.

## Development Workflow
- Features live in `specs/NNN-name/` with `spec.md`, `plan.md` and `tasks.md`. `tasks.md` is the source of truth for done and pending work, including the backlog.
- New work starts with `/speckit-specify` (or an edit to an existing spec), then `/speckit-plan` and `/speckit-tasks`. Run `/speckit-converge` to append remaining work as tasks.
- UI changes are shown as a preview and approved before they are built into the app.

**Version**: 1.0.0 | **Ratified**: 2026-12-15 | **Last Amended**: 2026-12-15
