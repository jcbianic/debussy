<script setup lang="ts">
import type { HomeThread } from "~/utils/home";
import type { AskReply } from "~/utils/receipt";

withDefaults(defineProps<{ thread: HomeThread; busy?: boolean; failure?: string; cancellable?: boolean; compact?: boolean }>(), { busy: false, failure: "", cancellable: true, compact: false });
const emit = defineEmits<{ send: [text: string]; answer: [card: number, reply: AskReply]; cancel: [] }>();
const { t } = useI18n();
const text = ref("");
const send = () => {
  const said = text.value.trim();
  if (!said) return;
  emit("send", said);
  text.value = "";
};
</script>

<template>
  <div class="thread__reply">
    <template v-if="thread.card">
      <BaseQuestion v-for="w in thread.waiting ?? []" :key="w.id" :line="w" :busy="busy" :failure="failure" :compact="compact" @reply="(r) => emit('answer', thread.card!, r)" />
    </template>
    <template v-else>
      <blockquote v-if="thread.said" class="thread__said" data-test="thread-said">{{ thread.said }}</blockquote>
      <BaseComposer v-model="text" surface="reply" :placeholder="t('shell.home.threads.reply.placeholder', { agent: thread.agent })" :label="t('shell.home.threads.reply.send')" :busy="busy" :failure="failure" data-test="thread-reply" @submit="send" />
      <button v-if="cancellable" type="button" class="link link--quiet" data-test="thread-reply-cancel" @click="emit('cancel')">{{ t('shell.home.threads.reply.cancel') }}</button>
    </template>
  </div>
</template>
