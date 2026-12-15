<script setup>
import { computed, ref } from 'vue'
import { Check } from '@lucide/vue'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { setSetting, setSystemProxy, state, trustCertificate } from '@/store'

const s = computed(() => state.status)
const busy = ref('')
const seen = computed(() => [...new Set(state.flows.map((f) => f.process).filter((p) => p && p !== 'Composer'))].sort())
const chosen = computed(() => (s.value?.settings.decrypt_processes || '').split(/[\n,]/).map((x) => x.trim()).filter(Boolean))
const typed = ref('')

const proxyOk = computed(() => !!s.value?.proxy_running)
const routeOk = computed(() => !!s.value?.system_proxy.enabled || !!s.value?.local)
const trustOk = computed(() => !!s.value?.ca_trusted)
const decryptOk = computed(() => s.value?.settings.decrypt === '1' && chosen.value.length > 0)
const ready = computed(() => proxyOk.value && routeOk.value)

async function run(name, fn) { busy.value = name; try { await fn() } finally { busy.value = '' } }
async function choose(name) {
  const list = new Set(chosen.value)
  list.has(name) ? list.delete(name) : list.add(name)
  await setSetting({ decrypt_processes: [...list].join('\n'), decrypt: list.size > 0 })
}
async function addTyped() { if (typed.value.trim()) { await choose(typed.value.trim()); typed.value = '' } }
</script>

<template>
  <div v-if="s" class="mx-auto w-full max-w-2xl px-6 py-10">
    <h1 class="text-balance text-2xl font-semibold tracking-tight">Start reading your app's traffic</h1>
    <p class="mb-7 mt-1.5 max-w-[56ch] text-sm text-muted-foreground">Four steps. If you only need plain HTTP, the first two are enough.</p>

    <ol class="divide-y border-y">
      <li v-for="(step, i) in [
        { t: 'The proxy is running', d: `Listening on ${s.proxy}. Nothing to do here.`, ok: proxyOk },
        { t: s.local ? `Capturing ${s.local} directly` : 'Send Windows traffic through it', d: s.local ? 'App capture hooks the app at the network level, so it does not depend on proxy settings.' : 'Turns on the Windows system proxy so apps use it without any setup. Your original setting comes back when you quit.', ok: routeOk },
        { t: 'Trust the certificate', d: 'Only needed to read HTTPS. Windows asks you to confirm. You can remove it later in Settings.', ok: trustOk },
        { t: 'Choose the app to decrypt', d: 'Only these apps have their HTTPS opened. Everything else keeps working untouched.', ok: decryptOk },
      ]" :key="i" class="grid grid-cols-[30px_1fr_auto] items-start gap-3.5 py-[18px]">
        <span class="grid size-6 place-items-center rounded-full border-[1.5px] font-semibold text-muted-foreground" :class="step.ok ? 'border-ok bg-ok text-primary-foreground' : 'border-input'">
          <Check v-if="step.ok" class="size-3.5" :stroke-width="3" /><template v-else>{{ i + 1 }}</template>
        </span>
        <div>
          <h2 class="mt-0.5 text-sm font-semibold">{{ step.t }}</h2>
          <p class="max-w-[52ch] text-muted-foreground">{{ step.d }}</p>
          <div v-if="i === 3" class="mt-2.5 space-y-2">
            <div class="flex flex-wrap gap-1.5">
              <button v-for="p in [...new Set([...seen, ...chosen])]" :key="p" class="h-[26px] rounded-full border px-2.5 hover:bg-accent"
                :class="chosen.includes(p) ? 'border-primary bg-primary text-primary-foreground hover:bg-primary' : 'text-muted-foreground'" @click="choose(p)">{{ p }}</button>
              <span v-if="!seen.length && !chosen.length" class="text-muted-foreground">Apps appear here as soon as they make a request.</span>
            </div>
            <form class="flex max-w-xs gap-2" @submit.prevent="addTyped"><Input v-model="typed" placeholder="Or type a name, e.g. MyHost.exe" class="h-8" /><Button type="submit" variant="outline" size="sm">Add</Button></form>
          </div>
        </div>
        <Button v-if="i === 1 && !routeOk" :disabled="busy === 'route'" @click="run('route', () => setSystemProxy(true))">Turn on</Button>
        <Button v-else-if="i === 2 && !trustOk" :disabled="busy === 'trust' || !s.ca_exists" @click="run('trust', trustCertificate)">Trust certificate</Button>
        <span v-else />
      </li>
    </ol>
    <p class="mt-5 text-muted-foreground">
      <template v-if="ready">Ready. Run your app and its requests will appear here.</template>
      <template v-else>Finish step 2 to start capturing.</template>
    </p>
  </div>
</template>
