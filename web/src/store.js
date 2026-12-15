import { computed, reactive, watch } from 'vue'
import { toCurl } from './api'
import { toast } from 'vue-sonner'
import { api } from './api'
import { matches, parseQuery } from './lib/query'

const saved = (() => { try { return JSON.parse(localStorage.getItem('inspector.prefs') || '{}') } catch { return {} } })()

export const state = reactive({
  flows: [],
  status: null,
  online: true,
  selected: new Set(),
  focus: null,
  filterText: '',
  view: 'traffic',
  composer: { method: 'GET', url: '', headers: '', body: '' },
  ruleDraft: null,
  paletteOpen: false,
  confirmClear: false,
  prefs: { dock: 'right', hideHttps: true, sources: true, theme: 'system', ...saved },
})

export const parsed = computed(() => parseQuery(state.filterText))
export const visibleFlows = computed(() =>
  state.flows.filter((f) => !(state.prefs.hideHttps && f.method === 'CONNECT') && matches(f, parsed.value.filters)))
export const focused = computed(() => state.flows.find((f) => f.id === state.focus) || null)

// ---------------------------------------------------------------- theme + prefs
export const ui = reactive({ dark: true })
const media = matchMedia('(prefers-color-scheme: dark)')
export function applyTheme() {
  const dark = state.prefs.theme === 'dark' || (state.prefs.theme === 'system' && media.matches)
  ui.dark = dark
  document.documentElement.classList.toggle('dark', dark)
  window.native?.setTheme?.(dark)
}
media.addEventListener('change', applyTheme)
watch(() => ({ ...state.prefs }), (p) => {
  localStorage.setItem('inspector.prefs', JSON.stringify(p))
  applyTheme()
}, { deep: true })
export function cycleTheme() {
  state.prefs.theme = ui.dark ? 'light' : 'dark'
}

// ---------------------------------------------------------------- polling
let timer
let fetching = false
export async function refresh() {
  if (fetching) return
  fetching = true
  try {
    const q = parsed.value.text
    const [flows, status] = await Promise.all([
      api('/api/flows' + (q ? '?q=' + encodeURIComponent(q) : '')),
      api('/api/status'),
    ])
    state.flows = flows
    state.status = status
    state.online = true
  } catch {
    state.online = false
  } finally {
    fetching = false
  }
}
let debounce
watch(() => parsed.value.text, () => { clearTimeout(debounce); debounce = setTimeout(refresh, 250) })
export function startPolling() { applyTheme(); refresh(); timer = setInterval(refresh, 1500) }
export function stopPolling() { clearInterval(timer) }

// ---------------------------------------------------------------- actions
export async function act(promise, ok) {
  try {
    const r = await promise
    if (ok) toast.success(ok)
    return r
  } catch (e) {
    toast.error(e.message || String(e))
  }
}
export async function setSetting(patch) {
  const s = await act(api('/api/settings', { method: 'POST', body: patch }))
  if (s) state.status = s
}
export const captureOn = () => state.status?.settings.capture !== '0'
export const toggleCapture = () => setSetting({ capture: !captureOn() })
export async function setSystemProxy(enabled) {
  const s = await act(api('/api/system-proxy', { method: 'POST', body: { enabled } }),
    enabled ? 'System proxy on. Apps now send traffic through the inspector.' : 'System proxy off. Your original setting is back.')
  if (s) state.status = s
}
export async function trustCertificate() {
  toast.info('Windows will ask you to confirm. Choose Yes.')
  const s = await act(api('/api/ca/trust', { method: 'POST', body: {} }), 'Certificate trusted. Restart the app you are testing.')
  if (s) state.status = s
}
export async function untrustCertificate() {
  const s = await act(api('/api/ca/untrust', { method: 'POST', body: {} }), 'Certificate removed.')
  if (s) state.status = s
}
export async function deleteFlows(ids) {
  await act(api('/api/flows/delete', { method: 'POST', body: { ids } }))
  ids.forEach((i) => state.selected.delete(i))
  if (state.focus && ids.includes(state.focus)) state.focus = null
  refresh()
}
export async function clearAll() {
  await act(api('/api/flows', { method: 'DELETE' }), 'Logs cleared')
  state.selected.clear()
  state.focus = null
  refresh()
}
export function exportHar() {
  const ids = [...state.selected]
  location.href = '/api/export.har' + (ids.length ? '?ids=' + ids.join(',') : '')
}
export function importHar() {
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = '.har,.json'
  input.onchange = async () => {
    const f = input.files[0]
    if (!f) return
    try {
      const r = await act(api('/api/import', { method: 'POST', body: JSON.parse(await f.text()) }))
      if (r) { toast.success(`Imported ${r.imported} sessions`); refresh() }
    } catch { toast.error('That file is not a valid HAR file.') }
  }
  input.click()
}
export function replay(f) {
  state.composer = { method: f.method, url: f.url, headers: f.headersText, body: f.request_body || '' }
  state.view = 'composer'
}
export function mockFrom(d) {
  state.ruleDraft = { enabled: true, name: 'Mock ' + d.host, match: d.url, match_type: 'contains', method: d.method, action: 'respond',
    params: { status: d.status || 200, content_type: d.content_type || 'application/json', body: d.response_body } }
  state.view = 'rules'
}

export async function copyCurl(id) {
  const d = await act(api('/api/flows/' + id))
  if (!d) return
  await navigator.clipboard.writeText(toCurl(d))
  toast.success('Copied as cURL')
}
export async function mockById(id) {
  const d = await act(api('/api/flows/' + id))
  if (d) mockFrom(d)
}
