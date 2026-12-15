<script setup>
import { computed } from 'vue'
import { Download, PanelLeft, Search, Trash2, Upload, X } from '@lucide/vue'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { ResizableHandle, ResizablePanel, ResizablePanelGroup } from '@/components/ui/resizable'
import { hasToken, toggleToken } from '@/lib/query'
import { exportHar, importHar, state, visibleFlows } from '@/store'
import Sources from '@/components/Sources.vue'
import TrafficGrid from '@/components/TrafficGrid.vue'
import SetupChecklist from '@/components/SetupChecklist.vue'
import Inspector from './Inspector.vue'

const quick = [['Errors', 'is', 'error'], ['Slower than 500 ms', 'time', '>500'], ['JSON', 'type', 'json']]
const toggle = (k, v) => { state.filterText = toggleToken(state.filterText, k, v) }
const on = (k, v) => hasToken(state.filterText, k, v)
const empty = computed(() => state.flows.length === 0 && !state.filterText)
const horizontal = computed(() => state.prefs.dock === 'right')
</script>

<template>
  <div class="flex h-full min-h-0">
    <Sources v-if="state.prefs.sources && !empty" />
    <div class="flex min-w-0 flex-1 flex-col">
      <div class="flex flex-wrap items-center gap-2 border-b bg-card px-3 py-2">
        <Tooltip>
          <TooltipTrigger as-child>
            <Button size="icon" variant="ghost" class="size-7" aria-label="Show or hide sources" @click="state.prefs.sources = !state.prefs.sources"><PanelLeft class="size-4" /></Button>
          </TooltipTrigger>
          <TooltipContent>Apps and hosts</TooltipContent>
        </Tooltip>
        <div class="relative min-w-60 flex-1">
          <Search class="absolute left-2.5 top-2 size-4 text-muted-foreground" />
          <Input id="filter-input" v-model="state.filterText" class="h-8 pl-8 pr-8" placeholder="Filter: status:4xx method:post host:api, or text in a body" autocomplete="off" spellcheck="false" />
          <button v-if="state.filterText" class="absolute right-2 top-2 text-muted-foreground hover:text-foreground" aria-label="Clear filter" @click="state.filterText = ''"><X class="size-4" /></button>
        </div>
        <button v-for="[label, k, v] in quick" :key="label" class="h-[26px] rounded-full border px-2.5 hover:bg-accent"
          :class="on(k, v) ? 'border-primary/50 bg-accent text-primary' : 'text-muted-foreground hover:text-foreground'" @click="toggle(k, v)">{{ label }}</button>
        <button class="h-[26px] rounded-full border px-2.5 hover:bg-accent" :class="state.prefs.hideHttps ? 'border-primary/50 bg-accent text-primary' : 'text-muted-foreground hover:text-foreground'"
          @click="state.prefs.hideHttps = !state.prefs.hideHttps">Hide HTTPS tunnels</button>
        <span class="ml-auto whitespace-nowrap text-muted-foreground">{{ visibleFlows.length }} of {{ state.flows.length }}</span>
        <Tooltip><TooltipTrigger as-child><Button size="icon" variant="ghost" class="size-7" aria-label="Export HAR" @click="exportHar"><Download class="size-4" /></Button></TooltipTrigger><TooltipContent>Export HAR (selected rows, or all)</TooltipContent></Tooltip>
        <Tooltip><TooltipTrigger as-child><Button size="icon" variant="ghost" class="size-7" aria-label="Import HAR" @click="importHar"><Upload class="size-4" /></Button></TooltipTrigger><TooltipContent>Import HAR</TooltipContent></Tooltip>
        <Button size="sm" variant="outline" :disabled="!state.flows.length" @click="state.confirmClear = true"><Trash2 class="size-4" /> Clear logs</Button>
      </div>

      <div v-if="empty" class="min-h-0 flex-1 overflow-auto"><SetupChecklist /></div>
      <ResizablePanelGroup v-else :key="state.prefs.dock" :direction="horizontal ? 'horizontal' : 'vertical'" class="min-h-0 flex-1">
        <ResizablePanel :default-size="horizontal ? 62 : 58" :min-size="25" class="flex min-h-0 flex-col"><TrafficGrid /></ResizablePanel>
        <ResizableHandle with-handle />
        <ResizablePanel :default-size="horizontal ? 38 : 42" :min-size="20" class="min-h-0"><Inspector /></ResizablePanel>
      </ResizablePanelGroup>
    </div>
  </div>
</template>
