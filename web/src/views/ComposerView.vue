<script setup>
import { ref } from 'vue'
import { Send } from '@lucide/vue'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { api, textToHeaders } from '@/api'
import { state, act, refresh } from '@/store'

const sending = ref(false)
const result = ref('')
const METHODS = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS']

async function send() {
  const c = state.composer
  sending.value = true
  result.value = ''
  const r = await act(api('/api/compose', { method: 'POST', body: { method: c.method, url: c.url, headers: textToHeaders(c.headers), body: c.body } }))
  sending.value = false
  if (r) { result.value = `Sent — response status ${r.status}. See it in Live Traffic as process "Composer".`; refresh() }
}
</script>

<template>
  <div class="mx-auto flex h-full max-w-4xl flex-col gap-4 overflow-auto p-6">
    <div>
      <h2 class="text-lg font-semibold">Composer</h2>
      <p class="text-sm text-muted-foreground">Build or replay a request. It is sent through the proxy so it is captured, subject to your rules, and can be paused at breakpoints. Redirects are not followed.</p>
    </div>
    <div class="flex gap-2">
      <Select v-model="state.composer.method">
        <SelectTrigger class="w-32"><SelectValue /></SelectTrigger>
        <SelectContent><SelectItem v-for="m in METHODS" :key="m" :value="m">{{ m }}</SelectItem></SelectContent>
      </Select>
      <Input v-model="state.composer.url" class="flex-1 font-mono" placeholder="https://api.example.com/v1/items" @keydown.enter="send" />
      <Button :disabled="sending || !state.composer.url" @click="send"><Send class="size-4" /> Send</Button>
    </div>
    <div class="grid flex-1 grid-cols-2 gap-4">
      <div class="flex flex-col gap-2"><Label>Headers (one per line, <code>Name: value</code>)</Label>
        <Textarea v-model="state.composer.headers" class="min-h-64 flex-1 font-mono text-xs" placeholder="Content-Type: application/json" /></div>
      <div class="flex flex-col gap-2"><Label>Body</Label>
        <Textarea v-model="state.composer.body" class="min-h-64 flex-1 font-mono text-xs" /></div>
    </div>
    <p v-if="result" class="text-sm text-emerald-500">{{ result }}</p>
  </div>
</template>
