// Filter language:  status:4xx  method:post,put  host:api  app:chrome  type:json  time:>500  size:>10k
//                   is:error|pending|paused|slow|tunnel   has:rule|comment|error     -key:value negates.
// Anything else is free text, searched in URLs and bodies by the server.
const KEYS = new Set(['status', 'method', 'host', 'app', 'process', 'type', 'time', 'size', 'is', 'has'])

export function parseQuery(text) {
  const filters = []
  const free = []
  const re = /(-?)([a-z]+):("([^"]*)"|\S+)|"([^"]*)"|\S+/gi
  let m
  while ((m = re.exec(text || ''))) {
    const key = m[2]?.toLowerCase()
    if (key && KEYS.has(key)) {
      filters.push({ neg: !!m[1], key: key === 'process' ? 'app' : key, val: (m[4] ?? m[3]).replace(/^"|"$/g, '') })
    } else {
      free.push(m[5] ?? m[0])
    }
  }
  return { filters, text: free.join(' ') }
}

function num(s) {
  const m = /^(\d+(?:\.\d+)?)([kmg]?)$/i.exec(s)
  if (!m) return NaN
  return parseFloat(m[1]) * ({ k: 1024, m: 1048576, g: 1073741824 }[m[2].toLowerCase()] || 1)
}
function compare(value, expr) {
  const m = /^(>=|<=|>|<|=)?(.+)$/.exec(expr)
  const n = num(m[2])
  if (value == null || Number.isNaN(n)) return false
  switch (m[1]) {
    case '>': return value > n
    case '>=': return value >= n
    case '<': return value < n
    case '<=': return value <= n
    default: return value === n
  }
}

function test(f, { key, val }) {
  const v = val.toLowerCase()
  switch (key) {
    case 'status':
      if (v === 'error') return f.status >= 400 || f.state === 'error'
      if (/^\dxx$/.test(v)) return String(f.status ?? '').startsWith(v[0])
      return compare(f.status, v)
    case 'method': return v.split(',').includes((f.method || '').toLowerCase())
    case 'host': return (f.host || '').toLowerCase().includes(v)
    case 'app': return (f.app || '').toLowerCase().includes(v)
    case 'type': return (f.content_type || '').toLowerCase().includes(v)
    case 'time': return compare(f.duration_ms, v)
    case 'size': return compare(f.res_size, v)
    case 'is':
      if (v === 'error') return f.status >= 400 || f.state === 'error'
      if (v === 'slow') return f.duration_ms > 1000
      if (v === 'paused') return !!f.state?.startsWith('paused')
      return f.state === v
    case 'has':
      if (v === 'rule') return !!f.rule
      if (v === 'comment') return !!f.comment
      if (v === 'error') return !!f.error
      return false
    default: return true
  }
}

export function matches(f, filters) {
  for (const flt of filters) if (test(f, flt) === flt.neg) return false
  return true
}

const tok = (key, val) => `${key}:${/\s/.test(val) ? `"${val}"` : val}`
export function hasToken(text, key, val) {
  const t = tok(key, val).toLowerCase()
  return (text || '').toLowerCase().split(/\s+/).includes(t)
}
export function toggleToken(text, key, val) {
  const t = tok(key, val)
  const parts = (text || '').match(/(?:[^\s"]+|"[^"]*")+/g) || []
  const i = parts.findIndex((p) => p.toLowerCase() === t.toLowerCase())
  if (i >= 0) parts.splice(i, 1)
  else parts.push(t)
  return parts.join(' ')
}
