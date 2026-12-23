<script setup lang="ts">
import type { Persona } from "~/utils/persona";
import type { Who } from "../../utils/chat";
import type { MessageView } from "../../utils/sessions";
const { shortTime } = useFormat();

defineProps<{ queue: MessageView[]; session: string; who?: Who; waiting?: boolean; persona?: Persona | null; harness?: string }>();
const { t } = useI18n();
const tongue = useTongue();
</script>

<template>
  <section v-if="queue.length" class="chat__run" data-state="next" :aria-label="t('session.queue.label')">
    <div class="chat__label">
      <b>{{ t('session.queue.next') }}</b>
      <span>{{ t('session.queue.waiting', { n: queue.length }) }}</span>
    </div>
    <div v-for="m in queue" :key="m.id ?? m.at" class="chat__said" data-state="waiting" :data-side="senderSpeaker(m, who, tongue).side" :data-sender="m.sender">
      <BasePersona :voice="senderSpeaker(m, who, tongue).voice" :side="senderSpeaker(m, who, tongue).side">
        <BaseBubble v-if="m.report" :side="senderSpeaker(m, who, tongue).bubble" wait data-test="bubble"><SessionReport :report="m.report" :who="reporter(m, who)" /></BaseBubble>
        <BaseBubble v-else :side="senderSpeaker(m, who, tongue).bubble" wait :copy="m.body" data-test="bubble">{{ m.body }}<SessionFiles :session="session" :files="m.files" /></BaseBubble>
      </BasePersona>
      <small class="chat__seen"><UIcon name="i-lucide-clock" class="icon-s" />{{ senderSpeaker(m, who, tongue).by }} · {{ shortTime(m.at) }} · {{ t('session.queue.unread') }}</small>
    </div>
    <BasePersona v-if="waiting" class="chat__agent" :voice="agentVoice(persona, harness)">
      <BaseBubble side="in" typing data-test="bubble-coming" />
    </BasePersona>
  </section>
</template>
