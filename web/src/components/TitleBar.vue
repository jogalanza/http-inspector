<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { ArrowRightLeft, Moon, Search, Sun } from '@lucide/vue'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { Button } from '@/components/ui/button'
import Kbd from './Kbd.vue'
import { captureOn, cycleTheme, state, toggleCapture, ui } from '@/store'

const now = ref(Date.now() / 1000)
let t
onMounted(() => { t = setInterval(() => { now.value = Date.now() / 1000 }, 1000) })
onUnmounted(() => clearInterval(t))

// last 60 seconds of traffic, one bar per second
const buckets = computed(() => {
  const b = new Array(60).fill(0)
  for (const f of state.flows) {
    const age = Math.floor(now.value - f.ts)
    if (age >= 0 && age < 60) b[59 - age]++
  }
  return b
})
const peak = computed(() => Math.max(4, ...buckets.value))
const perMin = computed(() => buckets.value.reduce((a, b) => a + b, 0))
const on = computed(() => captureOn())
</script>

<template>
  <header class="drag titlebar-pad flex h-10 shrink-0 items-center gap-4 border-b bg-card pl-3.5 pr-3">
    <div class="flex items-center gap-2 font-semibold tracking-tight">
      <span class="grid size-5 place-items-center rounded-md bg-primary text-primary-foreground"><ArrowRightLeft class="size-3" :stroke-width="2.4" /></span>
      http inspector
    </div>

    <Tooltip>
      <TooltipTrigger as-child>
        <button class="no-drag flex h-[26px] items-center gap-2 rounded-full border border-input pl-2.5 pr-3 font-medium hover:bg-accent" @click="toggleCapture">
          <span class="size-2 rounded-full" :class="on ? 'rec-dot bg-bad' : 'bg-muted-foreground'" />{{ on ? 'Capturing' : 'Paused' }}
        </button>
      </TooltipTrigger>
      <TooltipContent>{{ on ? 'Pause capture. Traffic still flows.' : 'Resume capture' }} <Kbd>Space</Kbd></TooltipContent>
    </Tooltip>

    <div class="hidden items-end gap-[1.5px] md:flex" style="height: 22px; width: 180px" aria-hidden="true">
      <i v-for="(v, i) in buckets" :key="i" class="flex-1 rounded-[1px]"
        :class="v ? 'bg-primary' : 'bg-border'" :style="{ height: Math.max(2, (v / peak) * 22) + 'px', opacity: v ? 0.4 + i / 100 : 1 }" />
    </div>
    <div class="hidden min-w-20 text-muted-foreground md:block"><b class="font-semibold text-foreground">{{ perMin }}</b> req/min</div>

    <div class="flex-1" />

    <button class="no-drag flex h-[26px] min-w-52 items-center gap-2 rounded-md border border-input px-2 text-muted-foreground hover:bg-accent hover:text-foreground"
      @click="state.paletteOpen = true">
      <Search class="size-4" /> <span>Search commands</span>
      <span class="ml-auto flex gap-1"><Kbd>Ctrl</Kbd><Kbd>K</Kbd></span>
    </button>
    <Tooltip>
      <TooltipTrigger as-child>
        <Button class="no-drag" size="icon" variant="ghost" aria-label="Switch theme" @click="cycleTheme">
          <Sun v-if="ui.dark" class="size-4" /><Moon v-else class="size-4" />
        </Button>
      </TooltipTrigger>
      <TooltipContent>Switch to {{ ui.dark ? 'light' : 'dark' }} theme</TooltipContent>
    </Tooltip>
  </header>
</template>
