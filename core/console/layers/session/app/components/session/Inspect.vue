<script setup lang="ts">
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
