# Feature Specification: http inspector core

**Feature Branch**: `001-http-inspector-core`
**Created**: 2026-12-15
**Status**: Implemented (v1 web UI); verification gaps listed in tasks.md
**Input**: "The app should function like Fiddler Everywhere. Assess the gap and fix issues." Primary use: read the HTTP/HTTPS calls a DLL makes through its host process on Windows.

## User Scenarios & Testing

### User Story 1 - See traffic from my app as it happens (Priority: P1)
I start the app, turn on capture, run my host process and watch its requests appear live, labelled with the process that made them.

**Why this priority**: it is the product. Everything else builds on a trustworthy live list.

**Independent Test**: start the app, `curl -x` a request through the proxy, see a row with the right process, method, status, size and timing within 2 seconds.

**Acceptance Scenarios**:
1. **Given** capture is on, **When** a process sends an HTTP request through the proxy, **Then** a row appears while the request is in flight and completes when the response arrives.
2. **Given** a gzip or brotli response, **When** I open it, **Then** the body is shown decoded.
3. **Given** Windows system proxy is enabled from the app, **When** a .NET or browser app makes a request, **Then** it is captured with no per-app configuration.

### User Story 2 - Read an HTTPS call (Priority: P1)
I trust the certificate once, choose my host process, and see decrypted HTTPS for that process only. Other apps are untouched.

**Acceptance Scenarios**:
1. **Given** the CA is trusted and decrypt is on for `MyHost.exe`, **When** it calls an HTTPS API, **Then** headers and bodies are visible.
2. **Given** another process (Chrome, OneDrive), **When** it connects, **Then** its traffic is tunneled untouched and cannot fail because of the proxy.
3. **Given** a client that does not trust the CA, **When** the handshake fails, **Then** a row explains why and names the process.

### User Story 3 - Inspect, search and filter (Priority: P2)
I filter by process, host, method, status or any text in a body, and inspect headers, pretty body, raw, query/form/cookies, hex, image and timing.

### User Story 4 - Change traffic: rules and breakpoints (Priority: P2)
I mock a response, block or rewrite a URL, delay a request, edit headers, or pause a request or response, edit it and resume.

### User Story 5 - Send and replay requests (Priority: P3)
I compose a request or replay a captured one. It goes through the proxy, so it is captured and obeys rules.

### User Story 6 - Share and keep evidence (Priority: P3)
I export selected sessions (or all) as HAR, import a HAR, copy a request as cURL, add comments, and clear logs.

### Edge Cases
- Preferred ports are busy: the app picks free ones and says so.
- The previous run was killed: the next start restores the Windows proxy and removes stale runtime state.
- A request targets the inspector's own port (stray local poller): it is not recorded.
- Very large bodies: stored truncated at 5 MB and flagged.
- Capture paused: traffic still flows and rules still apply, but nothing is recorded.

## Requirements

### Functional Requirements
- **FR-001**: Capture HTTP and (when enabled) HTTPS requests and responses via a local proxy, listing them live including in-flight requests.
- **FR-002**: Attribute each session to the originating Windows process (name and PID).
- **FR-003**: Decode compressed bodies for display and search.
- **FR-004**: Provide a system-proxy toggle that backs up and restores the user's original Windows proxy setting.
- **FR-005**: Decrypt HTTPS only when enabled, optionally only for chosen processes, with host exclusions; show tunnels and TLS failures as rows.
- **FR-006**: Offer search across URL, method, app, status and bodies, plus filters.
- **FR-007**: Provide rules: auto-respond, block, rewrite, delay, set request/response header, breakpoint on request/response.
- **FR-008**: Provide a composer and replay that route through the proxy.
- **FR-009**: Export and import HAR; copy as cURL; comments; delete selected; clear all.
- **FR-010**: Run as one backend process that exits when its launcher dies and restores system state.
- **FR-011**: Use dynamic ports with fallback, publishing the real ones via `runtime.json`, an `INSPECTOR_READY` line and `/api/status`.
- **FR-012**: Offer one-click certificate trust and untrust for the current user.
- **FR-013**: Protect the local API against DNS-rebinding and cross-site requests.

### Key Entities
- **Flow**: one HTTP exchange (request, response, timing, process, state, rule applied, comment).
- **Rule**: match (contains or regex, optional method) plus an action and parameters.
- **Setting**: capture, decrypt, host exclusions, decrypt-process list.
- **Runtime info**: pid, dashboard port, proxy port, URL.

## Success Criteria
- **SC-001**: A request through the proxy is visible with its process within 2 seconds.
- **SC-002**: After quitting by any route, the Windows proxy setting equals its original value.
- **SC-003**: With another app already on 8765 and 8080, the app still starts and works.
- **SC-004**: Turning on decryption for one process never produces TLS errors in other apps.

## Assumptions
- Windows 10/11, user-level permissions. Administrator rights are needed only for `-LocalCapture`.
- Apps that pin certificates, ignore the system proxy, or use raw sockets are out of scope for decryption.
- HTTP/1.1 and HTTP/2 over TCP only.
