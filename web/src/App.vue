<script setup>
import { computed, onMounted, onUnmounted } from 'vue'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Toaster } from '@/components/ui/sonner'
import { TooltipProvider } from '@/components/ui/tooltip'
import { clearAll, setSetting, startPolling, state, stopPolling, toggleCapture, trustCertificate } from '@/store'
import TitleBar from '@/components/TitleBar.vue'
import Rail from '@/components/Rail.vue'
import CommandPalette from '@/components/CommandPalette.vue'
import TrafficView from '@/views/TrafficView.vue'
import ComposerView from '@/views/ComposerView.vue'
import RulesView from '@/views/RulesView.vue'
import SettingsView from '@/views/SettingsView.vue'

function onKey(e) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); state.paletteOpen = !state.paletteOpen; return }
  if (state.paletteOpen) return
  const t = e.target
  const typing = t.closest?.('input,textarea,select,[contenteditable],[role=dialog]')
  if (typing) { if (e.key === 'Escape' && t.blur) t.blur(); return }
  if (e.key === '/') { e.preventDefault(); state.view = 'traffic'; setTimeout(() => document.getElementById('filter-input')?.focus(), 0) }
  else if (e.key === ' ' && (t === document.body || t.getAttribute?.('role') === 'grid')) { e.preventDefault(); toggleCapture() }
}
onMounted(() => { startPolling(); window.addEventListener('keydown', onKey) })
onUnmounted(() => { stopPolling(); window.removeEventListener('keydown', onKey) })
// First launch: offer to trust the certificate once. "Not now" is remembered; Settings keeps the button.
const askTrust = computed(() => { const s = state.status; return !!s && s.ca_exists && !s.ca_trusted && s.settings.ca_prompted !== '1' })
async function answerTrust(yes) {
  await setSetting({ ca_prompted: true })
  if (yes) await trustCertificate()
}
async function doClear() { state.confirmClear = false; await clearAll() }
</script>

<template>
  <TooltipProvider :delay-duration="300">
    <div class="flex h-full flex-col">
      <TitleBar />
      <div v-if="!state.online" class="bg-destructive px-4 py-1.5 text-center text-sm text-white">Lost connection to the inspector backend. Retrying…</div>
      <div class="flex min-h-0 flex-1">
        <Rail />
        <main class="min-w-0 flex-1">
          <TrafficView v-show="state.view === 'traffic'" />
          <ComposerView v-if="state.view === 'composer'" />
          <RulesView v-if="state.view === 'rules'" />
          <SettingsView v-if="state.view === 'settings'" />
        </main>
      </div>
    </div>

    <CommandPalette />
    <Dialog v-model:open="state.confirmClear">
      <DialogContent class="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Clear all logs?</DialogTitle>
          <DialogDescription>This permanently deletes all {{ state.flows.length }} captured sessions, including request and response bodies. It cannot be undone.</DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" @click="state.confirmClear = false">Cancel</Button>
          <Button variant="destructive" @click="doClear">Clear logs</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
    <Dialog :open="askTrust" @update:open="(o) => !o && answerTrust(false)">
      <DialogContent class="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Trust the certificate to read HTTPS?</DialogTitle>
          <DialogDescription>
            This app creates a certificate on your computer so it can open HTTPS traffic from the apps you choose. Windows will ask you to confirm. You can remove it any time in Settings. Skip this if you only need plain HTTP.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" @click="answerTrust(false)">Not now</Button>
          <Button @click="answerTrust(true)">Trust certificate</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
    <Toaster position="bottom-right" />
  </TooltipProvider>
</template>
