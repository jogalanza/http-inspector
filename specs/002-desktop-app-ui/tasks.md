---
description: "Task list for the desktop app and redesigned UI"
---

# Tasks: Desktop app and redesigned UI

**Input**: `specs/002-desktop-app-ui/` (spec.md, plan.md)
**Legend**: `[X]` done, `[ ]` pending. Nothing from Phase 3 onward is started; Phase 2 gates it.

## Phase 1: Design
- [X] T001 Design plan: palette, type, layout, signature elements, reviewed against generic defaults
- [X] T002 Clickable preview with sample data (live grid, pulse strip, inspector JSON tree, first-run setup, command palette, light and dark)
- [ ] T003 Preview approved by the owner, with feedback folded into the design (**gate for everything below**)

## Phase 2: Platform groundwork (already done, needed by the shell)
- [X] T010 Single-process backend with parent watchdog (`backend.py`)
- [X] T011 Dynamic ports, `runtime.json` and `INSPECTOR_READY` handshake
- [X] T012 CA trust and untrust endpoints, trust status
- [X] T013 `INSPECTOR_UI_DIR` and frozen-app path handling in `dashboard.py`
- [ ] T014 Move the database and runtime files to the per-user data folder when packaged

## Phase 3: Design system and shell (US3, FR-005, FR-013)
- [ ] T020 Tokens, fonts (Instrument Sans, JetBrains Mono) and scrollbars in `web/src/style.css`
- [ ] T021 App shell: titlebar with pulse strip and capture toggle, rail, sources, main, inspector
- [ ] T022 Theme: light, dark, follow system, persisted
- [ ] T023 Shared store: filter state, selection, preferences, keyboard layer

## Phase 4: Traffic experience (US3, FR-007 to FR-012)
- [ ] T030 Filter language parser and chips (`lib/query.js`)
- [ ] T031 Sources panel (apps, hosts, counts) wired to filters
- [ ] T032 Virtualized grid with status edge, method colours, duration bar, follow-latest pill
- [ ] T033 Command palette (shadcn Command) with session search
- [ ] T034 Keyboard shortcuts and visible focus states

## Phase 5: Inspector and tools (US4, US5)
- [ ] T040 Inspector: smart default tab, JSON tree with expand and copy, headers, raw, hex, image, timing, info
- [ ] T041 Dock inspector right or bottom; remember choice
- [ ] T042 Breakpoint banner and editor in the new style
- [ ] T043 Composer, Rules and Settings restyled; "Mock this response" and "Replay" from a session

## Phase 6: First run (US2, FR-006)
- [ ] T050 Setup checklist component with one-click proxy and certificate trust, plus process picker
- [ ] T051 Empty states that point to the next action; setup status dot on the rail

## Phase 7: Electron shell (US1, FR-001 to FR-004, FR-014)
- [ ] T060 `electron/` project: main, preload, window with titlebar overlay, theme sync
- [ ] T061 Backend lifecycle: spawn, parse `INSPECTOR_READY`, stop on quit, restore proxy
- [ ] T062 Single instance, tray menu (show, pause capture, quit), window state
- [ ] T063 Hardening: context isolation, navigation lock, external links in the browser, CSP
- [ ] T064 Native save dialog for HAR export
- [ ] T065 Smoke test: launch, window loads, backend ready, quit cleans up

## Phase 8: Packaging (FR-001)
- [ ] T070 PyInstaller build of `backend.exe` (mitmproxy, mitmproxy_rs, Flask, addon)
- [ ] T071 electron-builder NSIS installer bundling the backend and `web/dist`
- [ ] T072 App icon and installer branding
- [ ] T073 Clean-VM install, run, quit, uninstall test (confirm no leftovers)
- [ ] T074 `build.ps1` that produces the installer in one command

## Phase 9: Backlog (future enhancements)
- [ ] T100 Code signing for the installer and executable
- [ ] T101 Auto-update channel
- [ ] T102 Layout presets (compact, comfortable) and column chooser
- [ ] T103 Saved filters and views
- [ ] T104 Onboarding tour and in-app help for the filter language
- [ ] T105 Accessibility pass (screen reader labels, contrast audit, full keyboard coverage)
- [ ] T106 macOS and Linux feasibility (process attribution and proxy control differ per OS)
