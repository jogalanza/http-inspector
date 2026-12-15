const { app, BrowserWindow, dialog, ipcMain, shell } = require('electron')
const { spawn, spawnSync } = require('node:child_process')
const fs = require('node:fs')
const path = require('node:path')

const root = path.join(__dirname, '..')
// portable build: keep everything beside the exe so deleting that folder removes all traces
if (process.env.PORTABLE_EXECUTABLE_DIR) app.setPath('userData', path.join(process.env.PORTABLE_EXECUTABLE_DIR, 'http inspector data'))
const data = app.getPath('userData')
const colors = { dark: { color: '#111a2b', symbolColor: '#e6ebf5', bg: '#0b1220' }, light: { color: '#ffffff', symbolColor: '#0e1726', bg: '#f6f7f9' } }
let win = null
let backend = null
let origin = ''
let quitting = false

if (!app.requestSingleInstanceLock()) app.quit()
app.on('second-instance', () => { if (win) { if (win.isMinimized()) win.restore(); win.focus() } })

let localApps = []

function backendCommand() {
  const env = {
    ...process.env,
    INSPECTOR_DB: path.join(data, 'captures.db'),
    INSPECTOR_RUNTIME: path.join(data, 'runtime.json'),
    INSPECTOR_PARENT_PID: String(process.pid),
    PYTHONUNBUFFERED: '1',
  }
  if (app.isPackaged) {
    env.INSPECTOR_UI_DIR = path.join(process.resourcesPath, 'ui')
    return { cmd: path.join(process.resourcesPath, 'backend', 'backend.exe'), args: [], env, cwd: data }
  }
  env.INSPECTOR_UI_DIR = path.join(root, 'web', 'dist')
  return { cmd: path.join(root, '.venv', 'Scripts', 'python.exe'), args: [path.join(root, 'backend.py')], env, cwd: root }
}

// Restart the engine in app-capture mode (elevated, one UAC prompt) or back to the normal proxy mode.
// The elevated process can't be killed from here, but it exits by itself when this app closes.
ipcMain.handle('restart-capture', async (_e, apps) => {
  const list = (Array.isArray(apps) ? apps : []).map(String).filter((a) => /^[\w .()-]{1,80}$/.test(a))
  try {
    try { await fetch(origin + '/api/shutdown', { method: 'POST', headers: { 'X-Inspector': '1' } }) } catch {}
    await new Promise((r) => setTimeout(r, 800))
    stopBackend(); quitting = false
    localApps = list
    const info = await startBackend()
    origin = info.url
    if (win) await win.loadURL(origin)
    return { ok: true }
  } catch (e) {
    localApps = []
    try { const info = await startBackend(); origin = info.url; if (win) await win.loadURL(origin) } catch {}
    return { error: String(e.message || e) }
  }
})

function startBackend() {
  fs.mkdirSync(data, { recursive: true })
  const { cmd, args, env, cwd } = backendCommand()
  return new Promise((resolve, reject) => {
    const elevated = localApps.length > 0
    try { fs.rmSync(env.INSPECTOR_RUNTIME, { force: true }) } catch {}
    if (elevated) {
      // admin needed for OS-level capture: ShellExecute 'runas' shows the UAC prompt; readiness comes from runtime.json
      const argList = [...args, '--local', localApps.join(',')].map((a) => `'${a.replace(/'/g, "''")}'`).join(',')
      backend = spawn('powershell.exe', ['-NoProfile', '-WindowStyle', 'Hidden', '-Command',
        `Start-Process -Verb RunAs -WindowStyle Hidden -FilePath '${cmd.replace(/'/g, "''")}' -ArgumentList ${argList} -WorkingDirectory '${cwd.replace(/'/g, "''")}'`], { env, cwd, windowsHide: true })
      return new Promise((res, rej) => {
        let n = 0
        const t = setInterval(() => {
          try { const i = JSON.parse(fs.readFileSync(env.INSPECTOR_RUNTIME, 'utf8')); clearInterval(t); res(i) } catch {}
          if (++n > 180) { clearInterval(t); rej(new Error('App capture did not start. The administrator prompt may have been declined.')) }
        }, 500)
      })
    }
    backend = spawn(cmd, args, { env, cwd, windowsHide: true })
    let out = ''
    let tail = ''
    const timer = setTimeout(() => reject(new Error('The proxy engine did not start within 40 seconds.\n\n' + tail)), 40000)
    backend.stdout.on('data', (d) => {
      out += d
      const m = /INSPECTOR_READY (\{.*\})/.exec(out)
      if (m) { clearTimeout(timer); resolve(JSON.parse(m[1])) }
    })
    backend.stderr.on('data', (d) => { tail = (tail + d).slice(-1500) })
    backend.on('error', (e) => { clearTimeout(timer); reject(e) })
    backend.on('exit', (code) => {
      clearTimeout(timer)
      if (!quitting) reject(new Error(`The proxy engine stopped (exit code ${code}).\n\n${tail}`))
    })
  })
}

function stateFile() { return path.join(data, 'window.json') }
function loadState() { try { return JSON.parse(fs.readFileSync(stateFile(), 'utf8')) } catch { return {} } }

function createWindow() {
  const st = loadState()
  const c = colors.dark
  win = new BrowserWindow({
    width: st.width || 1360, height: st.height || 860, x: st.x, y: st.y, minWidth: 900, minHeight: 560,
    title: 'http inspector', backgroundColor: c.bg, show: false, autoHideMenuBar: true,
    titleBarStyle: 'hidden',
    titleBarOverlay: { color: c.color, symbolColor: c.symbolColor, height: 40 },
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false, sandbox: true },
  })
  win.setMenu(null)
  if (st.max) win.maximize()
  win.once('ready-to-show', () => win.show())
  win.loadURL(origin)
  // keep the window on our own origin; anything else opens in the browser
  win.webContents.setWindowOpenHandler(({ url }) => { if (/^https?:/.test(url)) shell.openExternal(url); return { action: 'deny' } })
  win.webContents.on('will-navigate', (e, url) => { if (!url.startsWith(origin)) { e.preventDefault(); if (/^https?:/.test(url)) shell.openExternal(url) } })
  win.on('close', () => {
    const b = win.getNormalBounds()
    try { fs.writeFileSync(stateFile(), JSON.stringify({ ...b, max: win.isMaximized() })) } catch {}
  })
  win.on('closed', () => { win = null })
}

ipcMain.on('theme', (_e, dark) => {
  const c = dark ? colors.dark : colors.light
  if (win) { win.setTitleBarOverlay({ color: c.color, symbolColor: c.symbolColor, height: 40 }); win.setBackgroundColor(c.bg) }
})

function stopBackend() {
  if (!backend) return
  const pid = backend.pid
  backend = null
  quitting = true
  // a hard kill skips the backend's own cleanup, so put the Windows proxy back ourselves
  spawnSync('taskkill', ['/PID', String(pid), '/T', '/F'], { windowsHide: true })
  const { cmd, args, env, cwd } = backendCommand()
  spawnSync(cmd, [...args, '--restore-proxy'], { env, cwd, windowsHide: true, timeout: 15000 })
  try { fs.rmSync(path.join(data, 'runtime.json'), { force: true }) } catch {}
}

app.on('before-quit', stopBackend)
app.on('window-all-closed', () => app.quit())

app.whenReady().then(async () => {
  if (quitting) return
  try {
    const info = await startBackend()
    origin = info.url
    createWindow()
  } catch (e) {
    dialog.showErrorBox('http inspector could not start', String(e.message || e))
    stopBackend()
    app.quit()
  }
})
