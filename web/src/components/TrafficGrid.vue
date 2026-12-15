<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { ArrowDown } from '@lucide/vue'
import { avatarColor, fmtBytes, methodText, tone, toneEdge, toneText } from '@/api'
import { deleteFlows, state, visibleFlows } from '@/store'

const ROW = 30
const HEAD = 28   // sticky header height; it lives inside the scroller so it shares the rows' width and stays pinned
const el = ref(null)
const scrollTop = ref(0)
const height = ref(400)
const width = ref(900)
const stick = ref(true)
const unseen = ref(0)
let ro

const rows = visibleFlows
const total = computed(() => rows.value.length)
const start = computed(() => Math.max(0, Math.floor(scrollTop.value / ROW) - 8))
const end = computed(() => Math.min(total.value, Math.ceil((scrollTop.value + height.value) / ROW) + 8))
const slice = computed(() => rows.value.slice(start.value, end.value))
const maxMs = computed(() => Math.max(600, ...rows.value.map((f) => f.duration_ms || 0)))

const mode = computed(() => (width.value > 880 ? 'full' : width.value > 660 ? 'mid' : 'narrow'))
const cols = computed(() => ({
  full: '3px 44px 60px 64px 132px minmax(0,1fr) 84px 64px 120px',
  mid: '3px 44px 60px 64px minmax(0,1fr) 64px 112px',
  narrow: '3px 56px 60px minmax(0,1fr) 92px',
}[mode.value]))

function onScroll() {
  scrollTop.value = el.value.scrollTop
  stick.value = el.value.scrollHeight - el.value.scrollTop - el.value.clientHeight < 40
  if (stick.value) unseen.value = 0
}
async function toBottom() {
  await nextTick()
  if (el.value) el.value.scrollTop = el.value.scrollHeight
  stick.value = true
  unseen.value = 0
}
watch(total, (n, o) => { if (stick.value) toBottom(); else unseen.value += Math.max(0, n - o) })
onMounted(() => {
  ro = new ResizeObserver(() => { height.value = el.value.clientHeight; width.value = el.value.clientWidth })
  ro.observe(el.value)
  toBottom()
})
onUnmounted(() => ro?.disconnect())

const label = (f) => f.state === 'pending' ? 'Pending' : f.state?.startsWith('paused') ? 'Paused' : f.state === 'tunnel' ? 'Tunnel'
  : f.status ?? (f.state === 'error' ? 'Failed' : '')
const parts = (f) => { try { const u = new URL(f.url); return [u.host, u.pathname, u.search] } catch { return [f.url, '', ''] } }
const bar = (ms) => (ms ? Math.max(3, Math.round((Math.log10(ms + 1) / Math.log10(maxMs.value + 1)) * 100)) : 0)

function pick(f, e) {
  if (e.ctrlKey || e.metaKey) {
    state.selected.has(f.id) ? state.selected.delete(f.id) : state.selected.add(f.id)
  } else if (e.shiftKey && state.focus) {
    const ids = rows.value.map((r) => r.id)
    const [a, b] = [ids.indexOf(state.focus), ids.indexOf(f.id)].sort((x, y) => x - y)
    state.selected = new Set(ids.slice(a, b + 1))
  } else {
    state.selected = new Set([f.id])
  }
  state.focus = f.id
  el.value.focus({ preventScroll: true })
}
function move(delta, abs) {
  const list = rows.value
  if (!list.length) return
  let i = list.findIndex((f) => f.id === state.focus)
  i = abs !== undefined ? abs : Math.max(0, Math.min(list.length - 1, i < 0 ? list.length - 1 : i + delta))
  state.focus = list[i].id
  state.selected = new Set([state.focus])
  const top = i * ROW                                   // row offset inside the list (header excluded)
  if (top < el.value.scrollTop) el.value.scrollTop = top
  else if (HEAD + top + ROW > el.value.scrollTop + el.value.clientHeight) el.value.scrollTop = HEAD + top + ROW - el.value.clientHeight
}
function key(e) {
  if (e.key === 'ArrowDown') move(1)
  else if (e.key === 'ArrowUp') move(-1)
  else if (e.key === 'Home') move(0, 0)
  else if (e.key === 'End') move(0, rows.value.length - 1)
  else if (e.key === 'Delete' && state.selected.size) deleteFlows([...state.selected])
  else if (e.key === 'Escape') { state.selected = new Set(); state.focus = null }
  else return
  e.preventDefault()
}
defineExpose({ toBottom })
</script>

<template>
  <div class="relative flex min-h-0 flex-1 flex-col bg-background">
    <div ref="el" class="min-h-0 flex-1 overflow-auto outline-none" tabindex="0" role="grid" aria-label="Captured sessions" @scroll.passive="onScroll" @keydown="key">
      <div class="sticky top-0 z-10 grid items-center gap-x-2.5 border-b bg-card pr-3 text-xs font-medium text-muted-foreground" :style="{ gridTemplateColumns: cols, height: HEAD + 'px' }" role="row">
        <span /><span v-if="mode !== 'narrow'" class="text-right">#</span><span>Method</span><span>Status</span>
        <span v-if="mode === 'full'">App</span><span>URL</span><span v-if="mode === 'full'">Type</span>
        <span v-if="mode !== 'narrow'" class="text-right">Size</span><span class="text-right">Time</span>
      </div>
      <div :style="{ height: total * ROW + 'px', position: 'relative' }">
        <div :style="{ transform: `translateY(${start * ROW}px)` }">
          <div v-for="f in slice" :key="f.id" role="row" class="grid cursor-default items-center gap-x-2.5 border-b border-border/50 pr-3 hover:bg-accent/50"
            :class="state.selected.has(f.id) ? 'bg-accent' : ''" :style="{ gridTemplateColumns: cols, height: ROW + 'px' }" @click="pick(f, $event)">
            <span class="h-full" :class="toneEdge[tone(f)]" />
            <span v-if="mode !== 'narrow'" class="text-right text-muted-foreground/70">{{ f.seq }}</span>
            <span class="text-xs font-semibold" :class="methodText(f.method)">{{ f.method }}</span>
            <span class="font-semibold" :class="toneText[tone(f)]">{{ label(f) }}</span>
            <span v-if="mode === 'full'" class="flex min-w-0 items-center gap-1.5 text-muted-foreground">
              <span class="grid size-4 shrink-0 place-items-center rounded text-[9px] font-semibold text-white" :style="{ background: avatarColor(f.app) }">{{ (f.app || '?')[0].toUpperCase() }}</span>
              <span class="truncate" :title="f.pid ? `${f.app} (PID ${f.pid})` : f.app">{{ f.app }}</span>
            </span>
            <span class="min-w-0 truncate" :title="f.error || f.url">
              <span class="text-muted-foreground">{{ parts(f)[0] }}</span>{{ parts(f)[1] }}<span class="text-muted-foreground/70">{{ parts(f)[2] }}</span>
              <span v-if="f.error" class="ml-2 text-bad">{{ f.error }}</span>
            </span>
            <span v-if="mode === 'full'" class="truncate text-muted-foreground/70">{{ (f.content_type || '').replace('application/', '') }}</span>
            <span v-if="mode !== 'narrow'" class="text-right text-muted-foreground">{{ fmtBytes(f.res_size) }}</span>
            <span class="flex items-center justify-end gap-2">
              <span class="h-1 flex-1 overflow-hidden rounded-full bg-border" :class="mode === 'narrow' ? 'hidden' : ''">
                <i class="block h-full rounded-full opacity-80" :class="f.status >= 500 ? 'bg-bad' : f.duration_ms > 1000 ? 'bg-warn' : 'bg-primary'" :style="{ width: bar(f.duration_ms) + '%' }" />
              </span>
              <b class="min-w-[44px] text-right font-medium text-muted-foreground">{{ f.duration_ms == null ? '' : f.duration_ms + ' ms' }}</b>
            </span>
          </div>
        </div>
      </div>
    </div>
    <button v-if="!stick && unseen" class="absolute bottom-3 left-1/2 flex -translate-x-1/2 items-center gap-1.5 rounded-full bg-primary px-3 py-1.5 font-semibold text-primary-foreground shadow-lg" @click="toBottom">
      <ArrowDown class="size-3.5" /> {{ unseen }} new
    </button>
  </div>
</template>
