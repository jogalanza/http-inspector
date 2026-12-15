---
description: "Task list for http inspector core"
---

# Tasks: http inspector core

**Input**: `specs/001-http-inspector-core/` (spec.md, plan.md)
**Legend**: `[X]` done. `[X]` with `(unverified)` means written but not yet exercised against real traffic (Constitution V). `[ ]` pending.

## Phase 1: Capture engine (US1)
- [X] T001 [US1] Persist flows from a mitmproxy addon with in-flight rows and upserts in `capture.py`, `store.py`
- [X] T002 [US1] Attribute sessions to a process and PID via the Windows TCP table in `capture.py` (verified live: curl.exe, chrome.exe)
- [X] T003 [US1] Store and search decoded (gzip/br/deflate) bodies in `capture.py` (verified live)
- [X] T004 [US1] Record tunnels and TLS handshake failures as rows in `capture.py`
- [X] T005 [US1] Pause capture without stopping traffic in `capture.py`
- [X] T006 [US1] Ignore requests aimed at the inspector's own ports in `capture.py`
- [X] T007 [US1] System proxy toggle with backup and restore in `dashboard.py` (restore verified; used live)

## Phase 2: HTTPS (US2)
- [X] T010 [US2] Decrypt toggle and host exclusions in `capture.py`, `dashboard.py`
- [X] T011 [US2] Decrypt only chosen processes (`decrypt_processes`) in `capture.py` (decision logic unit-tested; live HTTPS **unverified**)
- [X] T012 [US2] One-click CA trust and untrust endpoints `/api/ca/trust`, `/api/ca/untrust` in `dashboard.py` (**unverified**)
- [X] T013 [US2] CA trust status in `/api/status` (verified: reported untrusted before trust, trusted after)

## Phase 3: Inspect and search (US3)
- [X] T020 [US3] Search endpoint over URL, method, app, status, bodies in `dashboard.py` (verified)
- [X] T021 [US3] Detail endpoint with parsed headers, timing, truncation flags; raw body endpoint with safe content types in `dashboard.py`
- [X] T022 [US3] Web UI v1: grid, filters, inspector tabs, hex, image preview, timing in `web/src/`

## Phase 4: Rules and breakpoints (US4)
- [X] T030 [US4] Rules table and CRUD API with regex validation in `dashboard.py`, `store.py`
- [X] T031 [US4] Auto-respond rule (verified live)
- [X] T032 [US4] Block, rewrite, delay, set request/response header rules in `capture.py` (**unverified**)
- [X] T033 [US4] Request breakpoint with edit and resume/abort (verified live)
- [X] T034 [US4] Response breakpoint in `capture.py` (**unverified**)

## Phase 5: Compose, share (US5, US6)
- [X] T040 [US5] Composer endpoint routed through the proxy, tagged as `Composer` (verified live)
- [X] T041 [US6] HAR export and import, copy as cURL, comments, delete selected, clear all with dialog (HAR round-trip verified in-process)

## Phase 6: Platform and operations
- [X] T050 Request guard: Host/Origin allow-list plus `X-Inspector` header (verified)
- [X] T051 `start.ps1`: prerequisite checks, incremental Python/npm install and UI build (verified)
- [X] T052 Single-process `backend.py` with parent watchdog and signal handling (verified)
- [X] T053 Dynamic ports with exclusive-bind probing, `runtime.json`, `INSPECTOR_READY` (verified with 8765/8080 occupied)
- [X] T054 `start.ps1 -Restart/-Stop`, stale and legacy instance detection, `restart.bat` (already-running and -Stop verified from a scratch copy; -Restart is Stop + start, not run separately)
- [X] T055 Light/dark theme toggle (header and Settings), clear logs dialog
- [X] T056 `start.ps1` end to end with `backend.py` and `runtime.json`: build, start on fallback ports, already-running, -Stop (verified; `-SystemProxy`, `-Dev` and Ctrl+C cleanup not yet exercised)

## Phase 7: Verification gaps
- [ ] T060 Verify live HTTPS decryption for one process after trusting the CA, with another app unaffected
- [ ] T061 Verify block, rewrite, delay and header rules
- [ ] T062 Verify response breakpoints
- [ ] T063 Verify `-LocalCapture` with an elevated shell
- [ ] T064 Verify `/api/ca/trust` and `/api/ca/untrust` on a Windows account that has not trusted the CA
- [ ] T065 Add automated tests (pytest): request guard, search escaping, rule matching, HAR round-trip, decrypt policy, port picking

## Phase 8: Backlog (future enhancements)
- [ ] T100 WebSocket frame capture and viewer
- [ ] T101 Compare two sessions (request and response diff)
- [ ] T102 Saved composer requests, collections and variables
- [ ] T103 Retention: auto-prune by age or size; full-text index for large databases
- [ ] T104 Redact secrets (Authorization, cookies) on export; optional encrypted-at-rest database
- [ ] T105 Network throttling and latency injection rules
- [ ] T106 Rule import/export, ordering and priority controls
- [ ] T107 Per-process capture in the UI backed by local capture mode
- [ ] T108 CA rotation and a "remove everything this app installed" action
- [ ] T109 Persist UI preferences in the backend so they survive a port change (localStorage is per origin)
- [ ] T110 gRPC and HTTP/3 awareness (at minimum, label them instead of failing silently)
- [ ] T111 Response breakpoints and rules applied to a selected process only
