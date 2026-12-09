<script setup lang="ts">
// The content of the panel that reads a thread, with no drawer (`SessionThread` puts it in a slideover): the thread's title, who speaks in it, the way to its session's page,
// the layout's `nav` (the pile's arrows, which this layer does not know), the cross (it hides the panel), the row of gestures the layout gives (`actions`), and what was said and done in it, run by run, drawn by this layer's chat. In reading, unless the layout gives it a `footer` (the composer a conversation is replied by, T6: the layout holds the doors, this layer names none). A `default` content (the layout's, such as the end of the pile) takes the place of the reading and of the conversation, and then there may be no session: its link is drawn only when there is one. A read that failed says so. Presenter: the layout reads it.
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
