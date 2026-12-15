const { contextBridge, ipcRenderer } = require('electron')

// The only thing the page may ask the shell to do: recolour the window-control overlay to match the theme.
contextBridge.exposeInMainWorld('native', {
  restartCapture: (apps) => ipcRenderer.invoke('restart-capture', apps),
  setTheme: (dark) => ipcRenderer.send('theme', !!dark),
})
