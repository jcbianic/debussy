<script setup lang="ts">
import type { HomeThread } from "~/utils/home";
import type { AskReply } from "~/utils/receipt";

const props = withDefaults(defineProps<{ thread: HomeThread; far?: boolean; draft?: string; busy?: boolean; failure?: string; cancellable?: boolean; compact?: boolean }>(), { far: false, draft: "", busy: false, failure: "", cancellable: true, compact: false });   // `far`: its row is far from the screen, and its field but a place (ThreadRow.vue)
const emit = defineEmits<{ draft: [text: string]; send: [text: string]; answer: [card: number, reply: AskReply]; cancel: [] }>();
const { t } = useI18n();
// The text is the Home's (one draft per conversation): sending empties nothing, the Home does once the server took it.
const text = computed({ get: () => props.draft, set: (said: string) => emit("draft", said) });
const send = () => { const said = text.value.trim(); if (said) emit("send", said); };
</script>

<template>
  <div class="thread__reply">
    <template v-if="thread.card">
      <BaseQuestion v-for="w in thread.waiting ?? []" :key="w.id" :line="w" :busy="busy" :failure="failure" :compact="compact" @reply="(r) => emit('answer', thread.card!, r)" />
    </template>
    <template v-else>
      <blockquote v-if="thread.said" class="thread__said" data-test="thread-said">{{ thread.said }}</blockquote>
      <div v-if="far" class="composer" />
      <BaseComposer v-else v-model="text" surface="reply" :placeholder="t('shell.home.threads.reply.placeholder', { agent: thread.agent || thread.title })" :label="t('shell.home.threads.reply.send')" :busy="busy" :failure="failure" data-test="thread-reply" @submit="send" />
      <button v-if="cancellable" type="button" class="link link--quiet" data-test="thread-reply-cancel" @click="emit('cancel')">{{ t('shell.home.threads.reply.cancel') }}</button>
    </template>
  </div>
</template>
