# Feature Specification: Desktop app and redesigned UI

**Feature Branch**: `002-desktop-app-ui`
**Created**: 2026-12-15
**Status**: Design preview published, awaiting approval. Build not started.
**Input**: "Make this an Electron standalone app. The UI can still be improved: modern, intuitive, the best UI/UX, unlike a usual desktop app."
**Preview**: https://claude.ai/artifact/5qWZ219XL1T8NQJ3es79T8 (clickable, sample data, private to the owner)

## User Scenarios & Testing

### User Story 1 - Install and run without developer tools (Priority: P1)
I run one installer and open "http inspector" like any other app. No Python, Node or PowerShell scripts needed. Closing the window quits the backend and restores my Windows proxy.

**Independent Test**: on a clean Windows VM, run the installer, launch, capture a request, quit, confirm no leftover processes and the system proxy is unchanged.

**Acceptance Scenarios**:
1. **Given** ports 8765 and 8080 are used by other apps, **When** I launch, **Then** the app starts on free ports.
2. **Given** a second launch, **When** the app is already running, **Then** the existing window is focused.
3. **Given** the app is force-closed, **When** the backend notices, **Then** it exits and restores the system proxy.

### User Story 2 - First run tells me exactly what to do (Priority: P1)
A numbered checklist (proxy, route traffic, trust certificate, choose the app to decrypt) with one-click actions and plain-language results.

**Independent Test**: from a fresh profile, complete the four steps using only buttons; the certificate step shows the Windows confirmation and then a success state.

### User Story 3 - Find the one request fast (Priority: P1)
A live grid with a pulse strip, app and host sources, a filter language (`status:4xx method:post host:api`), quick filter chips, keyboard navigation and a command palette (Ctrl+K).

### User Story 4 - Read a request comfortably (Priority: P2)
An inspector with a collapsible JSON tree, smart default tab, headers, raw, hex, image, timing and info; dockable right or bottom.

### User Story 5 - Compose, mock and break (Priority: P2)
Composer, rules and breakpoints redesigned in the same language, reachable from the palette and from a selected session ("Replay", "Mock this response").

### Edge Cases
- Dark and light themes follow the OS until the user chooses.
- Window shows the Windows caption buttons over a custom titlebar.
- A very long list stays smooth (virtualized grid).
- Reduced-motion users get no animation.

## Requirements

### Functional Requirements
- **FR-001**: Package as a Windows installer (Electron) that bundles the backend; no prerequisites.
- **FR-002**: The shell starts the backend, reads the real ports from its `INSPECTOR_READY` line, loads the dashboard, and stops the backend on quit.
- **FR-003**: Single instance; tray icon with show, pause capture and quit.
- **FR-004**: Hardened window: context isolation on, node integration off, navigation limited to the local dashboard, external links open in the default browser.
- **FR-005**: Custom titlebar with a live activity (pulse) strip and a capture toggle.
- **FR-006**: First-run setup checklist with one-click certificate trust.
- **FR-007**: Sources panel (apps and hosts with counts) that filters the grid.
- **FR-008**: Filter query language plus chips; filters shown and removable.
- **FR-009**: Virtualized grid with status edge, method colour and inline duration bar; follow-latest with a "new requests" pill.
- **FR-010**: Inspector with JSON tree, smart default tab, dock right or bottom.
- **FR-011**: Command palette with navigation, capture, filter and session commands, plus session search.
- **FR-012**: Keyboard: `Ctrl+K`, `/`, `Up/Down`, `Esc`, `Delete`, `Space` (pause), `Ctrl+Enter` (send).
- **FR-013**: Theme: light, dark, follow system; persisted.
- **FR-014**: Save HAR through the native save dialog.

## Success Criteria
- **SC-001**: A new user completes setup and sees their first HTTPS request in under 3 minutes without leaving the app.
- **SC-002**: The grid scrolls at 60 fps with 5,000 rows.
- **SC-003**: Installer size under 250 MB; cold start to dashboard under 5 seconds.
- **SC-004**: Every action in the preview is reachable from the keyboard.

## Assumptions
- Windows 10/11 x64 only for v1.
- The design preview is the source of truth for look and feel; changes to it are agreed before they are built.
- The backend keeps the API from feature 001; new endpoints are additive.
