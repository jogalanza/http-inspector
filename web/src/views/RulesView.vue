<script setup>
import { onMounted, ref, watch } from 'vue'
import { Plus, Trash2, Pencil } from '@lucide/vue'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import { Badge } from '@/components/ui/badge'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api } from '@/api'
import { state, act } from '@/store'

const ACTIONS = {
  respond: 'Auto-respond (fake a response)', block: 'Block request', rewrite: 'Rewrite URL', delay: 'Delay request',
  set_request_header: 'Set request header', set_response_header: 'Set response header',
  breakpoint_request: 'Breakpoint on request', breakpoint_response: 'Breakpoint on response',
}
const rules = ref([])
const open = ref(false)
const draft = ref(null)
const blank = () => ({ enabled: true, name: '', match: '', match_type: 'contains', method: '', action: 'respond', params: { status: 200, content_type: 'application/json', body: '' } })

const load = async () => { rules.value = await act(api('/api/rules')) || [] }
onMounted(() => { load(); consumeDraft() })
function consumeDraft() { if (state.ruleDraft) { draft.value = state.ruleDraft; state.ruleDraft = null; open.value = true } }
watch(() => state.ruleDraft, consumeDraft)

function edit(r) { draft.value = JSON.parse(JSON.stringify(r)); open.value = true }
function add() { draft.value = blank(); open.value = true }
async function save() {
  const d = draft.value
  const r = await act(api(d.id ? '/api/rules/' + d.id : '/api/rules', { method: d.id ? 'PUT' : 'POST', body: { ...d, name: d.name || ACTIONS[d.action] } }), 'Rule saved')
  if (r) { rules.value = r; open.value = false }
}
async function toggle(r, v) { rules.value = await act(api('/api/rules/' + r.id, { method: 'PUT', body: { ...r, enabled: v } })) || rules.value }
async function remove(r) { rules.value = await act(api('/api/rules/' + r.id, { method: 'DELETE' })) || rules.value }
function setAction(a) {
  const defaults = { respond: { status: 200, content_type: 'application/json', body: '' }, block: { status: 403 }, rewrite: { to: '' },
    delay: { ms: 2000 }, set_request_header: { name: '', value: '' }, set_response_header: { name: '', value: '' } }
  draft.value.action = a
  draft.value.params = defaults[a] || {}
}
</script>

<template>
  <div class="mx-auto flex h-full max-w-5xl flex-col gap-4 overflow-auto p-6">
    <div class="flex items-center justify-between">
      <div>
        <h2 class="text-lg font-semibold">Rules</h2>
        <p class="text-sm text-muted-foreground">Auto-responders, blocking, rewriting, header edits, delays and breakpoints. Rules apply to proxied traffic as it passes through, in order.</p>
      </div>
      <Button @click="add"><Plus class="size-4" /> New rule</Button>
    </div>
    <Table>
      <TableHeader><TableRow>
        <TableHead class="w-16">On</TableHead><TableHead>Name</TableHead><TableHead>Action</TableHead><TableHead>Match</TableHead><TableHead class="w-24" />
      </TableRow></TableHeader>
      <TableBody>
        <TableRow v-for="r in rules" :key="r.id">
          <TableCell><Switch :model-value="!!r.enabled" @update:model-value="toggle(r, $event)" /></TableCell>
          <TableCell>{{ r.name }}</TableCell>
          <TableCell><Badge variant="secondary">{{ ACTIONS[r.action] }}</Badge></TableCell>
          <TableCell class="max-w-md truncate font-mono text-xs">
            <span v-if="r.method" class="mr-1 text-primary">{{ r.method }}</span>{{ r.match_type === 'regex' ? '/' + r.match + '/' : r.match }}
          </TableCell>
          <TableCell class="text-right">
            <Button size="icon" variant="ghost" @click="edit(r)"><Pencil class="size-4" /></Button>
            <Button size="icon" variant="ghost" @click="remove(r)"><Trash2 class="size-4" /></Button>
          </TableCell>
        </TableRow>
        <TableRow v-if="!rules.length"><TableCell colspan="5" class="py-10 text-center text-muted-foreground">No rules yet. Tip: select a session and press “Auto-respond” to mock it.</TableCell></TableRow>
      </TableBody>
    </Table>

    <Dialog v-model:open="open">
      <DialogContent class="max-h-[90vh] overflow-auto sm:max-w-xl" v-if="draft">
        <DialogHeader>
          <DialogTitle>{{ draft.id ? 'Edit rule' : 'New rule' }}</DialogTitle>
          <DialogDescription>Matches against the full request URL.</DialogDescription>
        </DialogHeader>
        <div class="grid gap-3">
          <div class="grid gap-1.5"><Label>Name</Label><Input v-model="draft.name" /></div>
          <div class="grid gap-1.5"><Label>Action</Label>
            <Select :model-value="draft.action" @update:model-value="setAction">
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent><SelectItem v-for="(label, k) in ACTIONS" :key="k" :value="k">{{ label }}</SelectItem></SelectContent>
            </Select>
          </div>
          <div class="grid grid-cols-[1fr_130px_110px] gap-2">
            <div class="grid gap-1.5"><Label>URL match</Label><Input v-model="draft.match" class="font-mono" placeholder="api.example.com/v1/orders" /></div>
            <div class="grid gap-1.5"><Label>Type</Label>
              <Select v-model="draft.match_type"><SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent><SelectItem value="contains">Contains</SelectItem><SelectItem value="regex">Regex</SelectItem></SelectContent></Select></div>
            <div class="grid gap-1.5"><Label>Method</Label><Input v-model="draft.method" placeholder="any" /></div>
          </div>

          <template v-if="draft.action === 'respond'">
            <div class="grid grid-cols-2 gap-2">
              <div class="grid gap-1.5"><Label>Status</Label><Input v-model.number="draft.params.status" type="number" /></div>
              <div class="grid gap-1.5"><Label>Content-Type</Label><Input v-model="draft.params.content_type" /></div>
            </div>
            <div class="grid gap-1.5"><Label>Body</Label><Textarea v-model="draft.params.body" class="h-40 font-mono text-xs" /></div>
          </template>
          <div v-else-if="draft.action === 'block'" class="grid gap-1.5"><Label>Status returned</Label><Input v-model.number="draft.params.status" type="number" /></div>
          <div v-else-if="draft.action === 'rewrite'" class="grid gap-1.5"><Label>Send to URL</Label><Input v-model="draft.params.to" class="font-mono" placeholder="http://localhost:5000/v1/orders" /></div>
          <div v-else-if="draft.action === 'delay'" class="grid gap-1.5"><Label>Delay (ms, max 60000)</Label><Input v-model.number="draft.params.ms" type="number" /></div>
          <div v-else-if="draft.action.startsWith('set_')" class="grid grid-cols-2 gap-2">
            <div class="grid gap-1.5"><Label>Header name</Label><Input v-model="draft.params.name" /></div>
            <div class="grid gap-1.5"><Label>Value</Label><Input v-model="draft.params.value" /></div>
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" @click="open = false">Cancel</Button>
          <Button :disabled="!draft.match" @click="save">Save rule</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  </div>
</template>
