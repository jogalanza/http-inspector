# Implementation Plan: Desktop app and redesigned UI

**Spec**: [spec.md](./spec.md) | **Status**: Planned

## Technical Context
- **Shell**: Electron (main + preload, no renderer Node access), `electron-builder` NSIS installer.
- **Backend packaging**: PyInstaller one-file `backend.exe` (mitmproxy + Flask + addon) shipped in `resources/`; in development the shell runs `python backend.py` from `.venv`.
- **UI**: Vue 3, Tailwind 4, shadcn-vue (reka-ui) in JavaScript; Instrument Sans and JetBrains Mono bundled locally; thin custom scrollbars.
- **Contract with the backend**: env `INSPECTOR_PARENT_PID`, `INSPECTOR_DB` (user data dir), `INSPECTOR_UI_DIR`; stdout `INSPECTOR_READY {json}`; `runtime.json`.

## Design (see the published preview)
- Palette: ink-blue surfaces with a single cobalt accent; status colours only for status.
- Layout: rail, sources, grid, inspector; flush panes with hairline dividers, no cards.
- Signature: titlebar pulse strip and per-row duration bars; status shown as a left edge plus a number.
- Setup is a true numbered sequence; everything else uses sentence-case labels.

## Structure (planned)
```text
electron/        main.js, preload.js, tray, window state, build config, icons
web/src/         App shell, TitleBar, Rail, Sources, TrafficGrid, Inspector, JsonTree,
                 CommandPalette, SetupChecklist, Composer, Rules, Settings, lib/query.js
backend.spec     PyInstaller spec (hidden imports for mitmproxy and mitmproxy_rs)
```

## Risks
- PyInstaller and `mitmproxy_rs` native modules: may need explicit collection flags; size may exceed target.
- Electron downloads its binary in a postinstall script; the machine's global `.npmrc` (`allow-scripts=protobufjs`) blocks it, so install with a project-level override or run `node node_modules/electron/install.js`.
- The shadcn-vue CLI also fails under that npmrc; use a throwaway `NPM_CONFIG_USERCONFIG`.
- `localStorage` is per origin, so a changed port resets UI preferences until T109 (backlog in feature 001) is done.
