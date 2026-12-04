<script setup lang="ts">
// A sub-session inspected from the tree: its conversation read-only (the runs, what was said to them, their tools), beside the tree. The page reads
// it and hands it over; × closes it, and its own page opens in full.
import type { Chat } from "../../utils/chat";

defineProps<{ id: string; name: string; chat: Chat; now: number }>();
const emit = defineEmits<{ close: [] }>();
</script>

<template>
  <aside class="linkpanel inspect" data-test="inspect" :aria-label="$t('session.inspect.label')">
    <header class="linkpanel__head">
      <div class="linkpanel__title"><b data-test="inspect-name">{{ name }}</b></div>
      <UButton :to="sessionPath({ id })" size="xs" variant="ghost" color="neutral" icon="i-lucide-arrow-up-right" data-test="inspect-open">{{ $t('session.inspect.open') }}</UButton>
      <button class="linkpanel__close" type="button" :aria-label="$t('session.close')" data-test="close" @click="emit('close')">×</button>
    </header>
    <SessionVerbatimRegion v-slot="{ reads, read, retry }" :session="id" :chat="chat">
      <SessionChat :chat="chat" :session="id" :now="now" :reads="reads" @unfold="read" @retry="retry" />
    </SessionVerbatimRegion>
  </aside>
</template>
