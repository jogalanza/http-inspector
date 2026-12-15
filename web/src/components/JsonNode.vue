<script setup>
import { computed, ref, watch } from 'vue'
import { ChevronRight } from '@lucide/vue'

const props = defineProps({
  k: { type: [String, Number], default: undefined },
  v: { type: null, default: null },
  last: { type: Boolean, default: true },
  depth: { type: Number, default: 0 },
  signal: { type: Object, default: () => ({ n: 0, open: true }) },
})
const isObj = computed(() => props.v !== null && typeof props.v === 'object')
const isArr = computed(() => Array.isArray(props.v))
const entries = computed(() => (isObj.value ? Object.entries(props.v) : []))
const open = ref(props.depth < 2)
const limit = ref(200)
watch(() => props.signal.n, () => { open.value = props.signal.open })
const [o, c] = [isArr.value ? '[' : '{', isArr.value ? ']' : '}']
const comma = computed(() => (props.last ? '' : ','))
const kind = computed(() => (typeof props.v === 'string' ? 's' : typeof props.v === 'number' ? 'n' : props.v === null ? 'z' : 'b'))
</script>

<template>
  <div class="font-mono text-xs leading-6">
    <div class="flex items-start">
      <button v-if="isObj && entries.length" class="mt-1 mr-0.5 grid size-4 shrink-0 place-items-center rounded text-muted-foreground hover:bg-accent"
        :aria-label="open ? 'Collapse' : 'Expand'" @click="open = !open">
        <ChevronRight class="size-3 transition-transform" :class="open ? 'rotate-90' : ''" />
      </button>
      <span v-else class="w-4 shrink-0" />
      <div class="min-w-0 break-all">
        <span v-if="k !== undefined" class="text-primary">"{{ k }}"<span class="text-muted-foreground">: </span></span>
        <template v-if="isObj">
          <span class="text-muted-foreground">{{ o }}</span>
          <template v-if="!entries.length"><span class="text-muted-foreground">{{ c }}{{ comma }}</span></template>
          <template v-else-if="!open">
            <button class="mx-1 text-muted-foreground hover:text-foreground" @click="open = true">{{ entries.length }} {{ isArr ? 'items' : 'keys' }}</button>
            <span class="text-muted-foreground">{{ c }}{{ comma }}</span>
          </template>
        </template>
        <template v-else>
          <span :class="{ 'text-ok': kind === 's', 'text-warn': kind === 'n', 'text-[#9b7bec]': kind === 'b', 'text-muted-foreground': kind === 'z' }">{{ kind === 's' ? JSON.stringify(v) : String(v) }}</span><span class="text-muted-foreground">{{ comma }}</span>
        </template>
      </div>
    </div>
    <div v-if="isObj && entries.length && open" class="ml-2 border-l pl-2">
      <JsonNode v-for="([kk, vv], i) in entries.slice(0, limit)" :key="kk" :k="isArr ? undefined : kk" :v="vv"
        :last="i === Math.min(entries.length, limit) - 1 && entries.length <= limit" :depth="depth + 1" :signal="signal" />
      <button v-if="entries.length > limit" class="ml-4 text-muted-foreground hover:text-foreground" @click="limit += 200">
        … {{ entries.length - limit }} more
      </button>
      <div class="-ml-2 pl-4 text-muted-foreground">{{ c }}{{ comma }}</div>
    </div>
  </div>
</template>
