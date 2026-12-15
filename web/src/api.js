export async function api(url, opts = {}) {
  const hasBody = opts.body !== undefined
  const r = await fetch(url, {
    method: opts.method ?? 'GET',
    headers: { 'X-Inspector': '1', ...(hasBody ? { 'Content-Type': 'application/json' } : {}) },
    body: hasBody ? JSON.stringify(opts.body) : undefined,
  })
  const j = await r.json().catch(() => null)
  if (!r.ok) throw new Error(j?.error || `${r.status} ${r.statusText}`)
  return j
}

export const fmtBytes = (n) =>
  n == null ? '' : n < 1024 ? `${n} B` : n < 1048576 ? `${(n / 1024).toFixed(1)} KB` : `${(n / 1048576).toFixed(1)} MB`

export const headerValue = (headers, name) =>
  (headers || []).find(([k]) => k.toLowerCase() === name.toLowerCase())?.[1] ?? ''

export function toCurl(f) {
  const q = (s) => `'${s.replace(/'/g, `'\\''`)}'`
  const parts = [`curl -X ${f.method} ${q(f.url)}`]
  for (const [k, v] of f.request_headers)
    if (!['content-length', 'host'].includes(k.toLowerCase())) parts.push(`-H ${q(`${k}: ${v}`)}`)
  if (f.request_body) parts.push(`--data-raw ${q(f.request_body)}`)
  return parts.join(' \\\n  ')
}

export const headersToText = (h) => (h || []).map(([k, v]) => `${k}: ${v}`).join('\n')
export const textToHeaders = (t) =>
  t.split('\n').map((l) => l.trim()).filter(Boolean).map((l) => {
    const i = l.indexOf(':')
    return i < 0 ? [l, ''] : [l.slice(0, i).trim(), l.slice(i + 1).trim()]
  })

export const statusClass = (f) =>
  f.state?.startsWith('paused') ? 'text-amber-500'
    : f.state === 'error' || f.status >= 500 || (f.status == null && f.state !== 'pending' && f.state !== 'tunnel') ? 'text-destructive'
    : f.status >= 400 ? 'text-orange-400'
    : f.status >= 300 ? 'text-sky-400'
    : f.status >= 200 ? 'text-emerald-500' : 'text-muted-foreground'

// status -> semantic tone used for the grid edge, status colour and pills
export function tone(f) {
  if (f.state === 'pending') return 'pend'
  if (f.state?.startsWith('paused')) return 'warn'
  if (f.state === 'error' || f.status >= 500) return 'bad'
  if (f.status >= 400) return 'warn'
  if (f.status >= 300) return 'redir'
  if (f.status >= 200) return 'ok'
  return 'muted'
}
export const toneText = { ok: 'text-ok', redir: 'text-info', warn: 'text-warn', bad: 'text-bad', pend: 'text-muted-foreground', muted: 'text-muted-foreground' }
export const toneEdge = { ok: 'bg-ok/50', redir: 'bg-info/60', warn: 'bg-warn', bad: 'bg-bad', pend: 'bg-info pending-edge', muted: 'bg-transparent' }
export const methodText = (m) => ({ GET: 'text-primary', POST: 'text-ok', PUT: 'text-warn', PATCH: 'text-[#9b7bec]', DELETE: 'text-bad' }[m] || 'text-muted-foreground')

// stable colour per app name for avatars
export function avatarColor(name) {
  let h = 0
  for (const c of name || '?') h = (h * 31 + c.charCodeAt(0)) % 360
  return `hsl(${h} 52% 46%)`
}
