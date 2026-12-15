<script setup>
import { computed } from 'vue'
import { hasToken, toggleToken } from '@/lib/query'
import { avatarColor } from '@/api'
import { state } from '@/store'

const list = computed(() => state.flows.filter((f) => !(state.prefs.hideHttps && f.method === 'CONNECT')))
function tally(key) {
  const m = new Map()
  for (const f of list.value) { const k = f[key]; if (k) m.set(k, (m.get(k) || 0) + 1) }
  return [...m.entries()].sort((a, b) => b[1] - a[1]).slice(0, 40)
}
const apps = computed(() => tally('app'))
const hosts = computed(() => tally('host'))
const toggle = (key, val) => { state.filterText = toggleToken(state.filterText, key, val) }
const on = (key, val) => hasToken(state.filterText, key, val)
</script>

<template>
  <aside class="w-52 shrink-0 overflow-auto border-r bg-card p-2">
    <h3 class="mx-2 mb-1.5 mt-1 text-xs font-semibold text-muted-foreground">Apps</h3>
    <p v-if="!apps.length" class="mx-2 text-muted-foreground">None yet</p>
    <button v-for="[name, n] in apps" :key="name" class="flex w-full items-center gap-2 rounded-md px-2 py-1 text-left hover:bg-accent"
      :class="on('app', name) ? 'bg-accent shadow-[inset_2px_0_0_var(--primary)]' : ''" @click="toggle('app', name)">
      <span class="grid size-5 shrink-0 place-items-center rounded text-[11px] font-semibold text-white" :style="{ background: avatarColor(name) }">{{ name[0].toUpperCase() }}</span>
      <span class="min-w-0 flex-1 truncate">{{ name }}</span><span class="text-muted-foreground">{{ n }}</span>
    </button>
    <h3 class="mx-2 mb-1.5 mt-5 text-xs font-semibold text-muted-foreground">Hosts</h3>
    <button v-for="[name, n] in hosts" :key="name" class="flex w-full items-center gap-2 rounded-md px-2 py-1 text-left text-xs hover:bg-accent"
      :class="on('host', name) ? 'bg-accent shadow-[inset_2px_0_0_var(--primary)]' : ''" @click="toggle('host', name)">
      <span class="min-w-0 flex-1 truncate">{{ name }}</span><span class="text-muted-foreground">{{ n }}</span>
    </button>
  </aside>
</template>
