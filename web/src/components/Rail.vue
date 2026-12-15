<script setup>
import { computed } from 'vue'
import { Activity, ListChecks, Send, Settings } from '@lucide/vue'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { state } from '@/store'

const errors = computed(() => state.flows.filter((f) => f.method !== 'CONNECT' && (f.status >= 400 || f.state === 'error')).length)
const needsSetup = computed(() => state.status && (!state.status.proxy_running || !state.status.system_proxy.enabled))
const items = [
  { id: 'traffic', label: 'Live traffic', icon: Activity },
  { id: 'composer', label: 'Composer', icon: Send },
  { id: 'rules', label: 'Rules', icon: ListChecks },
]
</script>

<template>
  <nav class="flex w-[52px] shrink-0 flex-col items-center gap-1 border-r bg-card py-2.5" aria-label="Sections">
    <Tooltip v-for="n in items" :key="n.id">
      <TooltipTrigger as-child>
        <button class="relative grid size-9 place-items-center rounded-lg text-muted-foreground hover:bg-accent hover:text-foreground"
          :class="state.view === n.id ? 'bg-accent text-primary' : ''" :aria-label="n.label" @click="state.view = n.id">
          <span v-if="state.view === n.id" class="absolute -left-2 top-2 bottom-2 w-[3px] rounded-r bg-primary" />
          <component :is="n.icon" class="size-[18px]" />
          <span v-if="n.id === 'traffic' && errors" class="absolute right-0.5 top-0.5 grid h-[15px] min-w-[15px] place-items-center rounded-full bg-bad px-1 text-[10px] font-semibold text-white">{{ errors > 99 ? '99+' : errors }}</span>
        </button>
      </TooltipTrigger>
      <TooltipContent side="right">{{ n.label }}<template v-if="n.id === 'traffic' && errors"> ({{ errors }} with errors)</template></TooltipContent>
    </Tooltip>
    <div class="flex-1" />
    <Tooltip>
      <TooltipTrigger as-child>
        <button class="relative grid size-9 place-items-center rounded-lg text-muted-foreground hover:bg-accent hover:text-foreground"
          :class="state.view === 'settings' ? 'bg-accent text-primary' : ''" aria-label="Settings and setup" @click="state.view = 'settings'">
          <span v-if="state.view === 'settings'" class="absolute -left-2 top-2 bottom-2 w-[3px] rounded-r bg-primary" />
          <Settings class="size-[18px]" />
          <span v-if="needsSetup" class="absolute right-1.5 top-1.5 size-[7px] rounded-full bg-warn" />
        </button>
      </TooltipTrigger>
      <TooltipContent side="right">Settings and setup<template v-if="needsSetup"> (setup not finished)</template></TooltipContent>
    </Tooltip>
  </nav>
</template>
