<script setup lang="ts">
import type { Persona } from "~/utils/persona";

defineProps<{ title: string; session: string; chat: Chat | null; error: boolean; now: number; persona: Persona | null }>();
defineEmits<{ hide: [] }>();
const slots = useSlots();
const { t } = useI18n();
</script>

<template>
  <header class="talk-head thread-head">
    <span v-if="persona" class="talk-head__who"><span class="talk-head__face"><BasePersonaFace :persona="persona" /></span><span class="talk-head__name">{{ persona.name }}</span></span>
    <h2 class="talk-head__title" data-test="thread-title">{{ title }}</h2>
    <UButton v-if="session" :to="sessionPath({ id: session })" size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" :label="t('session.thread.page')" data-test="thread-page" />
    <slot name="nav" />
    <UButton color="neutral" variant="ghost" size="sm" icon="i-lucide-x" :aria-label="t('session.thread.hide')" data-test="thread-hide" @click="$emit('hide')" />
  </header>
  <div v-if="slots.actions" class="thread-acts" data-test="thread-actions"><slot name="actions" /></div>
  <div class="talk__body">
    <slot v-if="slots.default" />
    <BaseNotice v-else-if="error" tone="bad" icon="i-lucide-circle-alert" data-test="thread-failed">{{ t('session.thread.failed') }}</BaseNotice>
    <SessionVerbatimRegion v-else-if="chat" v-slot="{ reads, read, retry }" :session="session" :chat="chat">
      <SessionChat :chat="chat" :session="session" :now="now" :reads="reads" @unfold="read" @retry="retry">
        <template v-if="slots.footer" #footer><slot name="footer" /></template>
      </SessionChat>
    </SessionVerbatimRegion>
    <BaseEmpty v-else data-test="thread-reading">{{ t('session.thread.reading') }}</BaseEmpty>
  </div>
</template>
