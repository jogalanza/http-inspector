<script setup>
import { computed, ref, watch } from 'vue'
import { Download } from '@lucide/vue'
import { toast } from 'vue-sonner'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Switch } from '@/components/ui/switch'
import { Textarea } from '@/components/ui/textarea'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import SetupChecklist from '@/components/SetupChecklist.vue'
import { setSetting, setSystemProxy, state, trustCertificate, untrustCertificate } from '@/store'

const s = computed(() => state.status)
const native = !!window.native?.restartCapture
const apps = ref('')
const busy = ref(false)
async function restartCapture(list) {
  busy.value = true
  try {
    const r = await window.native.restartCapture(list.split(/[,\n]/).map((x) => x.trim()).filter(Boolean))
    if (r && r.error) toast.error(r.error)
  } finally { busy.value = false }
}
const only = ref('')
const exclude = ref('')
watch(() => s.value?.settings.decrypt_processes, (v) => { if (v !== undefined && only.value === '') only.value = v }, { immediate: true })
watch(() => s.value?.settings.tls_exclude, (v) => { if (v !== undefined && exclude.value === '') exclude.value = v }, { immediate: true })
const seen = computed(() => [...new Set(state.flows.map((f) => f.process).filter((p) => p && p !== 'Composer'))].sort())
const add = (p) => { if (!only.value.split('\n').map((x) => x.trim().toLowerCase()).includes(p.toLowerCase())) only.value = (only.value.trim() + '\n' + p).trim() }
</script>

<template>
  <div class="h-full overflow-auto">
    <div v-if="s" class="mx-auto max-w-3xl space-y-8 px-6 py-8">
      <SetupChecklist class="!px-0 !py-0" />

      <section>
        <h2 class="mb-3 text-base font-semibold">Appearance</h2>
        <div class="divide-y rounded-lg border">
          <div class="flex items-center justify-between p-4">
            <div><div class="font-medium">Theme</div><div class="text-muted-foreground">System follows Windows.</div></div>
            <ToggleGroup type="single" variant="outline" :model-value="state.prefs.theme" @update:model-value="(v) => v && (state.prefs.theme = v)">
              <ToggleGroupItem value="system">System</ToggleGroupItem><ToggleGroupItem value="light">Light</ToggleGroupItem><ToggleGroupItem value="dark">Dark</ToggleGroupItem>
            </ToggleGroup>
          </div>
          <div class="flex items-center justify-between p-4">
            <div><div class="font-medium">Inspector position</div><div class="text-muted-foreground">Beside the list, or below it.</div></div>
            <ToggleGroup type="single" variant="outline" :model-value="state.prefs.dock" @update:model-value="(v) => v && (state.prefs.dock = v)">
              <ToggleGroupItem value="right">Right</ToggleGroupItem><ToggleGroupItem value="bottom">Bottom</ToggleGroupItem>
            </ToggleGroup>
          </div>
        </div>
      </section>

      <section>
        <h2 class="mb-3 text-base font-semibold">Capture</h2>
        <div class="divide-y rounded-lg border">
          <div class="flex items-center justify-between p-4">
            <div><div class="font-medium">Proxy engine</div><div class="text-muted-foreground">Listening on {{ s.proxy }}. The port changes on its own if another app uses it.</div></div>
            <Badge :variant="s.proxy_running ? 'secondary' : 'destructive'">{{ s.proxy_running ? 'Running' : 'Not running' }}</Badge>
          </div>
          <div class="flex items-center justify-between p-4">
            <div><div class="font-medium">Record traffic</div><div class="text-muted-foreground">When off, traffic still flows and rules still apply, but nothing is saved.</div></div>
            <Switch :model-value="s.settings.capture === '1'" @update:model-value="setSetting({ capture: $event })" />
          </div>
          <div class="flex items-center justify-between gap-6 p-4">
            <div><div class="font-medium">Windows system proxy</div><div class="text-muted-foreground">Apps send traffic through the inspector with no setup. Your original setting is restored when you turn this off or quit.</div></div>
            <Switch :disabled="!s.system_proxy.supported" :model-value="s.system_proxy.enabled" @update:model-value="setSystemProxy" />
          </div>
        </div>
      </section>

      <section v-if="native || s.local">
        <h2 class="mb-3 text-base font-semibold">Capture by app</h2>
        <div class="space-y-3 rounded-lg border p-4">
          <p class="text-muted-foreground">Use this when the app ignores the Windows system proxy and nothing shows up. It captures the app's traffic directly, even if the app bypasses proxy settings. Windows asks for administrator permission, and the app restarts.</p>
          <div v-if="s.local" class="flex items-center justify-between"><span>Now capturing <b>{{ s.local }}</b></span><Badge variant="secondary">App capture on</Badge></div>
          <div class="flex gap-2"><Input v-model="apps" placeholder="MyHost.exe, other.exe" class="max-w-sm" /><Button :disabled="!apps.trim() || busy" @click="restartCapture(apps)">Capture these apps</Button>
            <Button v-if="s.local" variant="outline" :disabled="busy" @click="restartCapture('')">Back to system proxy</Button></div>
          <div v-if="seen.length" class="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">Seen:
            <button v-for="p in seen" :key="p" class="rounded border px-1.5 py-0.5 hover:bg-accent" @click="apps = [...new Set([...apps.split(',').map((x) => x.trim()).filter(Boolean), p])].join(', ')">+ {{ p }}</button></div>
          <p v-if="!native" class="text-xs text-muted-foreground">In the browser version, start with <code>start.ps1 -LocalCapture MyHost.exe</code> from an administrator terminal.</p>
        </div>
      </section>

      <section>
        <h2 class="mb-3 text-base font-semibold">HTTPS</h2>
        <div class="divide-y rounded-lg border">
          <div class="flex items-center justify-between gap-6 p-4">
            <div><div class="font-medium">Decrypt HTTPS</div><div class="text-muted-foreground">Leave off if you only need plain HTTP. When on, choose the apps below so other apps keep working.</div></div>
            <Switch :model-value="s.settings.decrypt === '1'" @update:model-value="setSetting({ decrypt: $event })" />
          </div>
          <div class="space-y-2 p-4">
            <div class="font-medium">Only decrypt these apps</div>
            <div class="text-muted-foreground">One per line, for example <code>MyHost.exe</code>. Empty means every app.</div>
            <Textarea v-model="only" class="h-20 font-mono text-xs" placeholder="MyHost.exe" />
            <div v-if="seen.length" class="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">Seen:
              <button v-for="p in seen" :key="p" class="rounded border px-1.5 py-0.5 hover:bg-accent" @click="add(p)">+ {{ p }}</button></div>
            <Button size="sm" variant="outline" @click="setSetting({ decrypt_processes: only })">Save apps</Button>
          </div>
          <div class="space-y-2 p-4">
            <div class="font-medium">Never decrypt these hosts</div>
            <div class="text-muted-foreground">One per line. Use for apps that pin certificates, such as <code>sharepoint.com</code>.</div>
            <Textarea v-model="exclude" class="h-20 font-mono text-xs" placeholder="update.microsoft.com" />
            <Button size="sm" variant="outline" @click="setSetting({ tls_exclude: exclude })">Save hosts</Button>
          </div>
          <div class="space-y-3 p-4">
            <div class="flex items-center justify-between">
              <div><div class="font-medium">Certificate</div><div class="text-muted-foreground">Trust it only on a test machine, and remove it when you are done.</div></div>
              <Badge :variant="s.ca_trusted ? 'secondary' : 'outline'">{{ s.ca_trusted ? 'Trusted' : s.ca_exists ? 'Not trusted' : 'Not created yet' }}</Badge>
            </div>
            <div class="flex flex-wrap gap-2">
              <Button v-if="!s.ca_trusted" size="sm" :disabled="!s.ca_exists" @click="trustCertificate">Trust certificate</Button>
              <Button v-else size="sm" variant="outline" @click="untrustCertificate">Remove trust</Button>
              <Button as="a" href="/api/ca.pem" size="sm" variant="outline" :disabled="!s.ca_exists"><Download class="size-4" /> Download .pem</Button>
            </div>
          </div>
        </div>
      </section>

      <p class="text-muted-foreground">The App column comes from the Windows connection table. Elevated apps may show as a PID only. Add <code>X-Inspector-App: name</code> to a request to override the label; it is removed before the request is forwarded.</p>
    </div>
  </div>
</template>
