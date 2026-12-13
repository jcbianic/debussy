<script setup lang="ts">
// A question that waits for the Director, set where it waits (a tile, the Home): who asks (the label of the session that wrote it), the text
// cut by the CSS to what the place allows (`compact`: the tile's one-line excerpt; the Home gives it whole), and « Répondre », which opens a composer
// in place; it emits `reply` with the first kind the line can be answered by (`answerable[0]`) and the question's place. Presenter: the page sends.
import type { Schemas } from "~/utils/gateway.gen";
import type { AskReply } from "~/utils/receipt";

const props = withDefaults(defineProps<{ line: Schemas["WaitingLine"]; compact?: boolean; busy?: boolean; failure?: string }>(), { compact: false, busy: false, failure: "" });
const emit = defineEmits<{ reply: [reply: AskReply] }>();
const { t } = useI18n();
const open = ref(false);
const text = ref("");
const kind = computed(() => props.line.answerable[0]?.id ?? "");
const send = () => {
  if (!text.value.trim() || !kind.value) return;
  emit("reply", { kind: kind.value, to: props.line.id, text: text.value.trim() });
  text.value = "";
  open.value = false;
};
</script>

<template>
  <div class="question" :data-compact="compact || undefined" data-test="question">
    <p class="question__who" data-test="question-who"><BasePersonaFace v-if="line.actor_name" :persona="{ id: line.agent, name: line.actor_name, has_face: line.has_face }" size="s" /><b>{{ line.actor_name || line.label }}</b></p>
    <p class="question__text" data-test="question-text">{{ line.text }}</p>
    <BaseComposer v-if="open" v-model="text" surface="reply" :about="`card-line:${line.id}`" :placeholder="t('shell.question.placeholder')" :label="t('shell.question.send')" :busy="busy" :failure="failure" data-test="question-composer" @submit="send" />
    <span class="question__acts">
      <button v-if="!open && kind" type="button" class="question__reply" data-test="question-reply" @click="open = true"><UIcon name="i-lucide-message-circle-reply" class="icon-s" />{{ t('shell.question.reply') }}</button>
      <button v-else-if="open" type="button" class="question__cancel" data-test="question-cancel" @click="open = false">{{ t('shell.question.cancel') }}</button>
      <slot />
    </span>
  </div>
</template>
