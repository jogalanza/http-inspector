<script setup>
import { computed } from 'vue'
import { Activity, Download, Eye, FilterX, Gauge, ListChecks, Moon, PanelBottom, PanelRight, Pause, Play, Send, Settings, ShieldCheck, Trash2, TriangleAlert, Upload, Wifi } from '@lucide/vue'
import { CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList, CommandSeparator } from '@/components/ui/command'
import Kbd from './Kbd.vue'
import { toggleToken } from '@/lib/query'
import { captureOn, copyCurl, cycleTheme, deleteFlows, exportHar, focused, importHar, mockById, replay, setSetting, setSystemProxy,
  state, toggleCapture, trustCertificate, visibleFlows } from '@/store'
import { api, headersToText } from '@/api'

const close = () => { state.paletteOpen = false }
const run = (fn) => () => { close(); fn() }
const st = computed(() => state.status)
const toggleFilter = (k, v) => { state.filterText = toggleToken(state.filterText, k, v) }
const topApps = computed(() => {
  const m = new Map()
  for (const f of state.flows) if (f.app) m.set(f.app, (m.get(f.app) || 0) + 1)
  return [...m.entries()].sort((a, b) => b[1] - a[1]).slice(0, 6).map(([n]) => n)
})
const recent = computed(() => visibleFlows.value.slice(-30).reverse())
async function replayFocused() {
  const d = await api('/api/flows/' + focused.value.id)
  replay({ ...d, headersText: headersToText(d.request_headers.filter(([k]) => !['content-length', 'host', 'connection', 'accept-encoding'].includes(k.toLowerCase()))) })
}
const pathOf = (u) => { try { const x = new URL(u); return x.host + x.pathname } catch { return u } }
</script>

<template>
  <CommandDialog v-model:open="state.paletteOpen" title="Command palette" description="Search commands and sessions">
    <CommandInput placeholder="Type a command, or search sessions by URL" />
    <CommandList class="max-h-[420px]">
      <CommandEmpty>Nothing matches. Try a command name or part of a URL.</CommandEmpty>

      <CommandGroup heading="Capture">
        <CommandItem value="capture pause resume toggle" @select="run(toggleCapture)()"><component :is="captureOn() ? Pause : Play" /> {{ captureOn() ? 'Pause capture' : 'Resume capture' }}<span class="ml-auto"><Kbd>Space</Kbd></span></CommandItem>
        <CommandItem value="clear logs delete all sessions" @select="run(() => (state.confirmClear = true))()"><Trash2 /> Clear logs</CommandItem>
        <CommandItem value="system proxy windows route traffic" @select="run(() => setSystemProxy(!st?.system_proxy.enabled))()"><Wifi /> Turn system proxy {{ st?.system_proxy.enabled ? 'off' : 'on' }}</CommandItem>
        <CommandItem value="decrypt https toggle" @select="run(() => setSetting({ decrypt: st?.settings.decrypt !== '1' }))()"><Eye /> Turn HTTPS decryption {{ st?.settings.decrypt === '1' ? 'off' : 'on' }}</CommandItem>
        <CommandItem v-if="st && !st.ca_trusted" value="trust certificate ca install" @select="run(trustCertificate)()"><ShieldCheck /> Trust the certificate</CommandItem>
      </CommandGroup>

      <CommandGroup v-if="focused" heading="Selected session">
        <CommandItem value="replay selected request" @select="run(replayFocused)()"><Play /> Replay request</CommandItem>
        <CommandItem value="copy curl selected" @select="run(() => copyCurl(focused.id))()"><Send /> Copy as cURL</CommandItem>
        <CommandItem value="mock response auto respond selected" @select="run(() => mockById(focused.id))()"><Gauge /> Mock this response</CommandItem>
        <CommandItem value="delete selected session" @select="run(() => deleteFlows([...state.selected]))()"><Trash2 /> Delete selected</CommandItem>
      </CommandGroup>

      <CommandGroup heading="Filter">
        <CommandItem value="filter errors only status 4xx 5xx" @select="run(() => toggleFilter('is', 'error'))()"><TriangleAlert /> Errors only</CommandItem>
        <CommandItem value="filter slow requests over 1 second" @select="run(() => toggleFilter('time', '>1000'))()"><Gauge /> Slower than 1 second</CommandItem>
        <CommandItem value="filter json responses" @select="run(() => toggleFilter('type', 'json'))()"><Activity /> JSON only</CommandItem>
        <CommandItem v-for="a in topApps" :key="a" :value="`filter by app ${a}`" @select="run(() => toggleFilter('app', a))()"><Activity /> Only {{ a }}</CommandItem>
        <CommandItem value="hide show https tunnels" @select="run(() => (state.prefs.hideHttps = !state.prefs.hideHttps))()"><Eye /> {{ state.prefs.hideHttps ? 'Show' : 'Hide' }} HTTPS tunnels</CommandItem>
        <CommandItem v-if="state.filterText" value="clear filter reset" @select="run(() => (state.filterText = ''))()"><FilterX /> Clear filter</CommandItem>
      </CommandGroup>

      <CommandGroup heading="Go to">
        <CommandItem value="go live traffic" @select="run(() => (state.view = 'traffic'))()"><Activity /> Live traffic</CommandItem>
        <CommandItem value="go composer send request" @select="run(() => (state.view = 'composer'))()"><Send /> Composer</CommandItem>
        <CommandItem value="go rules breakpoints mock" @select="run(() => (state.view = 'rules'))()"><ListChecks /> Rules</CommandItem>
        <CommandItem value="go settings setup guide certificate" @select="run(() => (state.view = 'settings'))()"><Settings /> Settings and setup</CommandItem>
      </CommandGroup>

      <CommandGroup heading="View and files">
        <CommandItem value="switch theme dark light" @select="run(cycleTheme)()"><Moon /> Switch theme</CommandItem>
        <CommandItem value="dock inspector bottom right" @select="run(() => (state.prefs.dock = state.prefs.dock === 'right' ? 'bottom' : 'right'))()">
          <component :is="state.prefs.dock === 'right' ? PanelBottom : PanelRight" /> Dock inspector {{ state.prefs.dock === 'right' ? 'at the bottom' : 'on the right' }}
        </CommandItem>
        <CommandItem value="export har save" @select="run(exportHar)()"><Download /> Export HAR</CommandItem>
        <CommandItem value="import har open" @select="run(importHar)()"><Upload /> Import HAR</CommandItem>
      </CommandGroup>

      <CommandSeparator />
      <CommandGroup v-if="recent.length" heading="Recent sessions">
        <CommandItem v-for="f in recent" :key="f.id" :value="`session ${f.method} ${f.url} ${f.app}`" @select="run(() => { state.view = 'traffic'; state.selected = new Set([f.id]); state.focus = f.id })()">
          <span class="w-12 font-mono text-xs font-semibold">{{ f.method }}</span><span class="truncate">{{ pathOf(f.url) }}</span><span class="ml-auto text-muted-foreground">{{ f.status ?? '' }}</span>
        </CommandItem>
      </CommandGroup>
    </CommandList>
  </CommandDialog>
</template>
