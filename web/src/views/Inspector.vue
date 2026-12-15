<script setup>
import { computed, ref, watch } from 'vue'
import { ChevronsDownUp, ChevronsUpDown, Copy, Gauge, PanelBottom, PanelRight, Pause, Play, RotateCcw, Square } from '@lucide/vue'
import { toast } from 'vue-sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Table, TableBody, TableCell, TableRow } from '@/components/ui/table'
import JsonNode from '@/components/JsonNode.vue'
import { api, fmtBytes, headerValue, headersToText, methodText, textToHeaders, tone, toCurl, toneText } from '@/api'
import { act, focused, mockFrom, refresh, replay, state } from '@/store'

const detail = ref(null)
const tab = ref('response')
const sub = ref('body')
const hex = ref({ request: '', response: '' })
const comment = ref('')
const edit = ref({ __for: '', method: '', url: '', status: '', headers: '', body: '' })
const signal = ref({ n: 0, open: true })

const sig = computed(() => focused.value && [focused.value.state, focused.value.status, focused.value.res_size, focused.value.comment].join('|'))

async function load() {
  if (!state.focus) { detail.value = null; return }
  try {
    const d = await api('/api/flows/' + state.focus)
    const fresh = !detail.value || detail.value.id !== d.id
    detail.value = d
    if (fresh) {
      comment.value = d.comment || ''
      hex.value = { request: '', response: '' }
      tab.value = d.status || d.state === 'error' ? 'response' : 'request'
      sub.value = (tab.value === 'response' ? d.response_body : d.request_body) ? 'body' : 'headers'
    }
    if (d.state?.startsWith('paused') && !edit.value.__for.startsWith(d.id + d.state)) {
      const req = d.state === 'paused:request'
      edit.value = { __for: d.id + d.state, method: d.method, url: d.url, status: d.status ?? '',
        headers: headersToText(req ? d.request_headers : d.response_headers), body: req ? d.request_body : d.response_body }
      tab.value = req ? 'request' : 'response'
    }
  } catch { detail.value = null }
}
watch(() => state.focus, load, { immediate: true })
watch(sig, load)

const msg = (s) => detail.value && ({
  headers: detail.value[s + '_headers'], body: detail.value[s + '_body'], size: detail.value[s + '_body_size'], cut: detail.value[s + '_body_cut'],
})
const parsedBody = (s) => { const b = msg(s)?.body; if (!b) return { ok: false }; try { return { ok: true, value: JSON.parse(b) } } catch { return { ok: false } } }
const urlParts = computed(() => { try { const u = new URL(detail.value.url); return { host: u.host, path: u.pathname + u.search } } catch { return { host: detail.value?.url, path: '' } } })

function raw(s) {
  const d = detail.value, m = msg(s)
  const first = s === 'request' ? `${d.method} ${urlParts.value.path} ${d.http_version || 'HTTP/1.1'}` : `${d.http_version || 'HTTP/1.1'} ${d.status ?? ''}`
  return `${first}\n${headersToText(m.headers)}\n\n${m.body}`
}
function params(s) {
  const d = detail.value, out = []
  if (s === 'request') {
    try { new URL(d.url).searchParams.forEach((v, k) => out.push(['Query', k, v])) } catch {}
    if (headerValue(d.request_headers, 'content-type').includes('x-www-form-urlencoded')) new URLSearchParams(d.request_body).forEach((v, k) => out.push(['Form', k, v]))
    for (const c of headerValue(d.request_headers, 'cookie').split(';').filter(Boolean)) { const i = c.indexOf('='); out.push(['Cookie', c.slice(0, i).trim(), c.slice(i + 1).trim()]) }
  } else {
    for (const [k, v] of d.response_headers) if (k.toLowerCase() === 'set-cookie') out.push(['Set-Cookie', v.split('=')[0], v.slice(v.indexOf('=') + 1)])
  }
  return out
}
async function loadHex(s) {
  if (hex.value[s]) return
  const r = await fetch(`/api/flows/${detail.value.id}/body/${s === 'request' ? 'req' : 'res'}`)
  const b = new Uint8Array(await r.arrayBuffer()).slice(0, 8192)
  const lines = []
  for (let i = 0; i < b.length; i += 16) {
    const c = [...b.slice(i, i + 16)]
    lines.push(i.toString(16).padStart(8, '0') + '  ' + c.map((x) => x.toString(16).padStart(2, '0')).join(' ').padEnd(47) + '  ' + c.map((x) => (x >= 32 && x < 127 ? String.fromCharCode(x) : '.')).join(''))
  }
  hex.value[s] = lines.join('\n') || '(empty)'
}
watch([sub, tab, () => detail.value?.id], () => { if (sub.value === 'hex' && detail.value && (tab.value === 'request' || tab.value === 'response')) loadHex(tab.value) })

const isImage = computed(() => /^image\/(png|jpe?g|gif|bmp|webp)/.test(detail.value?.content_type || ''))
const timings = computed(() => {
  const t = detail.value?.timing || {}, ms = (a, b) => (t[a] != null && t[b] != null ? Math.max(0, (t[b] - t[a]) * 1000) : null)
  const total = ms('request_start', 'response_end') || 1, origin = t.request_start || 0
  const rows = [['Connect to server', 'server_connect_start', 'server_tcp'], ['TLS handshake', 'server_tcp', 'server_tls'], ['Send request', 'request_start', 'request_end'],
    ['Wait for first byte', 'request_end', 'response_start'], ['Receive response', 'response_start', 'response_end']]
    .map(([n, a, b]) => ({ n, v: ms(a, b), at: t[a] != null ? Math.max(0, (t[a] - origin) * 1000) : 0 })).filter((r) => r.v != null)
  return { rows, total }
})
const info = computed(() => { const d = detail.value; return [
  ['App', d.process ? `${d.process}${d.pid ? ' (PID ' + d.pid + ')' : ''}` : d.app], ['Host', d.host], ['Remote IP', d.remote_ip], ['Protocol', d.http_version], ['State', d.state],
  ['Request size', fmtBytes(d.request_body_size)], ['Response size', fmtBytes(d.res_size)], ['Content type', d.content_type], ['Rule applied', d.rule], ['Error', d.error]] })

async function saveComment() { await act(api('/api/flows/' + detail.value.id, { method: 'PATCH', body: { comment: comment.value } }), 'Comment saved'); refresh() }
const curl = async () => { await navigator.clipboard.writeText(toCurl(detail.value)); toast.success('Copied as cURL') }
const copyText = async (t) => { await navigator.clipboard.writeText(t); toast.success('Copied') }
function doReplay() {
  const skip = ['content-length', 'host', 'connection', 'accept-encoding']
  replay({ ...detail.value, headersText: headersToText(detail.value.request_headers.filter(([k]) => !skip.includes(k.toLowerCase()))) })
}
async function resume(abort) {
  const e = edit.value, req = detail.value.state === 'paused:request'
  const edits = req ? { method: e.method, url: e.url, headers: textToHeaders(e.headers), body: e.body } : { status: e.status, headers: textToHeaders(e.headers), body: e.body }
  await act(api(`/api/flows/${detail.value.id}/resume`, { method: 'POST', body: { abort, edits } }), abort ? 'Request aborted' : 'Resumed')
  edit.value = { __for: '', method: '', url: '', status: '', headers: '', body: '' }
  setTimeout(() => { refresh(); load() }, 500)
}
const expand = (open) => { signal.value = { n: signal.value.n + 1, open } }
</script>

<template>
  <div class="flex h-full min-h-0 flex-col overflow-hidden bg-card">
    <div v-if="!detail" class="grid flex-1 place-items-center p-8 text-center text-muted-foreground">
      <div><p class="font-medium text-foreground">No request selected</p><p class="mt-1">Pick a row to see its headers, body and timing. Use the arrow keys to move.</p></div>
    </div>
    <template v-else>
      <div class="border-b px-3.5 pb-2.5 pt-3">
        <div class="mb-1 flex items-center gap-2">
          <span class="text-xs font-semibold" :class="methodText(detail.method)">{{ detail.method }}</span>
          <Badge variant="outline" class="font-semibold" :class="toneText[tone(detail)]">{{ detail.status ?? detail.state }}</Badge>
          <span class="text-muted-foreground">{{ detail.duration_ms != null ? detail.duration_ms + ' ms' : '' }}<template v-if="detail.res_size"> · {{ fmtBytes(detail.res_size) }}</template></span>
          <Badge v-if="detail.truncated" variant="destructive">Body cut at 5 MB</Badge>
          <div class="flex-1" />
          <Button size="icon" variant="ghost" class="size-7" :aria-label="state.prefs.dock === 'right' ? 'Dock at the bottom' : 'Dock on the right'" :title="state.prefs.dock === 'right' ? 'Dock at the bottom' : 'Dock on the right'"
            @click="state.prefs.dock = state.prefs.dock === 'right' ? 'bottom' : 'right'">
            <component :is="state.prefs.dock === 'right' ? PanelBottom : PanelRight" class="size-4" />
          </Button>
        </div>
        <div class="break-all text-[15px] font-semibold tracking-tight">{{ urlParts.host }}</div>
        <div class="break-all font-mono text-xs text-muted-foreground">{{ urlParts.path }}</div>
        <div class="mt-2.5 flex flex-wrap gap-1.5">
          <Button size="sm" variant="outline" @click="doReplay"><RotateCcw class="size-4" /> Replay</Button>
          <Button size="sm" variant="outline" @click="curl"><Copy class="size-4" /> Copy as cURL</Button>
          <Button size="sm" variant="outline" @click="mockFrom(detail)"><Gauge class="size-4" /> Mock this response</Button>
        </div>
      </div>

      <div v-if="detail.state?.startsWith('paused')" class="space-y-2 border-b bg-warn/10 p-3">
        <div class="flex items-center gap-2 font-medium text-warn"><Pause class="size-4" /> Held at a breakpoint: {{ detail.state === 'paused:request' ? 'request' : 'response' }}. Edit it, then resume. It resumes on its own after 5 minutes.</div>
        <div v-if="detail.state === 'paused:request'" class="flex gap-2"><Input v-model="edit.method" class="w-28 font-mono" /><Input v-model="edit.url" class="flex-1 font-mono" /></div>
        <Input v-else v-model="edit.status" class="w-28 font-mono" placeholder="Status" />
        <div class="grid grid-cols-2 gap-2"><Textarea v-model="edit.headers" class="h-24 font-mono text-xs" placeholder="Header: value" /><Textarea v-model="edit.body" class="h-24 font-mono text-xs" placeholder="Body" /></div>
        <div class="flex gap-2"><Button size="sm" @click="resume(false)"><Play class="size-4" /> Resume</Button><Button size="sm" variant="destructive" @click="resume(true)"><Square class="size-4" /> Abort</Button></div>
      </div>

      <div class="flex gap-0.5 border-b px-3 pt-2" role="tablist">
        <button v-for="t in [['request', 'Request'], ['response', 'Response'], ['timing', 'Timing'], ['info', 'Info']]" :key="t[0]" role="tab" :aria-selected="tab === t[0]"
          class="-mb-px border-b-2 px-2.5 py-1.5 font-medium" :class="tab === t[0] ? 'border-primary text-foreground' : 'border-transparent text-muted-foreground hover:text-foreground'" @click="tab = t[0]">{{ t[1] }}</button>
      </div>

      <div v-if="tab === 'request' || tab === 'response'" class="flex min-h-0 flex-1 flex-col">
        <div class="flex items-center gap-1 px-3 py-2">
          <button v-for="s in [['body', 'Body'], ['headers', 'Headers'], ['raw', 'Raw'], ['params', tab === 'request' ? 'Query and cookies' : 'Cookies'], ['hex', 'Hex'], ...(tab === 'response' && isImage ? [['image', 'Image']] : [])]" :key="s[0]"
            class="rounded px-2 py-0.5" :class="sub === s[0] ? 'bg-accent font-semibold text-primary' : 'text-muted-foreground hover:bg-accent hover:text-foreground'" @click="sub = s[0]">{{ s[1] }}</button>
          <div class="flex-1" />
          <template v-if="sub === 'body' && parsedBody(tab).ok">
            <Button size="icon" variant="ghost" class="size-7" title="Expand all" aria-label="Expand all" @click="expand(true)"><ChevronsUpDown class="size-4" /></Button>
            <Button size="icon" variant="ghost" class="size-7" title="Collapse all" aria-label="Collapse all" @click="expand(false)"><ChevronsDownUp class="size-4" /></Button>
          </template>
          <Button v-if="sub === 'body' && msg(tab).body" size="icon" variant="ghost" class="size-7" title="Copy body" aria-label="Copy body" @click="copyText(msg(tab).body)"><Copy class="size-4" /></Button>
        </div>
        <div class="min-h-0 flex-1 overflow-auto px-3.5 pb-4">
          <p v-if="msg(tab).cut" class="mb-2 text-xs text-warn">Showing the first 512 KB of {{ fmtBytes(msg(tab).size) }}.</p>
          <template v-if="sub === 'body'">
            <JsonNode v-if="parsedBody(tab).ok" :v="parsedBody(tab).value" :signal="signal" />
            <pre v-else-if="msg(tab).body" class="whitespace-pre-wrap break-all font-mono text-xs">{{ msg(tab).body }}</pre>
            <p v-else class="text-muted-foreground">{{ tab === 'response' && detail.state === 'pending' ? 'Waiting for the response…' : 'This message has no body.' }}</p>
          </template>
          <Table v-else-if="sub === 'headers'" class="font-mono text-xs">
            <TableBody>
              <TableRow v-for="([k, v], i) in msg(tab).headers" :key="i"><TableCell class="w-52 py-1 align-top font-semibold text-primary">{{ k }}</TableCell><TableCell class="whitespace-normal break-all py-1">{{ v }}</TableCell></TableRow>
              <TableRow v-if="!msg(tab).headers.length"><TableCell class="text-muted-foreground">No headers yet</TableCell></TableRow>
            </TableBody>
          </Table>
          <pre v-else-if="sub === 'raw'" class="whitespace-pre-wrap break-all font-mono text-xs">{{ raw(tab) }}</pre>
          <Table v-else-if="sub === 'params'" class="font-mono text-xs">
            <TableBody>
              <TableRow v-for="(p, i) in params(tab)" :key="i"><TableCell class="w-24 py-1"><Badge variant="secondary">{{ p[0] }}</Badge></TableCell><TableCell class="w-48 py-1 font-semibold">{{ p[1] }}</TableCell><TableCell class="whitespace-normal break-all py-1">{{ p[2] }}</TableCell></TableRow>
              <TableRow v-if="!params(tab).length"><TableCell class="text-muted-foreground">Nothing to show</TableCell></TableRow>
            </TableBody>
          </Table>
          <pre v-else-if="sub === 'hex'" class="font-mono text-xs">{{ hex[tab] || 'Loading…' }}</pre>
          <img v-else-if="sub === 'image'" :src="`/api/flows/${detail.id}/body/res?as=image`" class="max-w-full rounded border" alt="Response image" />
        </div>
      </div>

      <div v-else-if="tab === 'timing'" class="min-h-0 flex-1 space-y-3 overflow-auto p-4">
        <div v-for="r in timings.rows" :key="r.n" class="grid grid-cols-[150px_1fr_72px] items-center gap-3 text-xs">
          <span>{{ r.n }}</span>
          <div class="relative h-2 rounded-full bg-border"><i class="absolute inset-y-0 rounded-full bg-primary" :style="{ left: (r.at / timings.total) * 100 + '%', width: Math.max(1.5, (r.v / timings.total) * 100) + '%' }" /></div>
          <span class="text-right tabular-nums text-muted-foreground">{{ r.v.toFixed(1) }} ms</span>
        </div>
        <p v-if="!timings.rows.length" class="text-muted-foreground">No timing yet. Tunnels, mocked responses and pending requests have none.</p>
        <p v-else class="text-xs text-muted-foreground">Total {{ timings.total.toFixed(1) }} ms</p>
      </div>

      <div v-else class="min-h-0 flex-1 space-y-4 overflow-auto p-4">
        <Table class="text-xs"><TableBody>
          <TableRow v-for="[k, v] in info" :key="k"><TableCell class="w-36 py-1 text-muted-foreground">{{ k }}</TableCell><TableCell class="whitespace-normal break-all py-1" :class="k === 'Error' && v ? 'text-bad' : ''">{{ v || '–' }}</TableCell></TableRow>
        </TableBody></Table>
        <div class="flex gap-2"><Input v-model="comment" placeholder="Add a comment" @keydown.enter="saveComment" /><Button variant="outline" @click="saveComment">Save</Button></div>
      </div>
    </template>
  </div>
</template>
