<script setup lang="ts">
// The conversation with the author of a version, in a panel opened from the rail of its page: what was said and done in its session,
// drawn by the Session layer's components, and below it the message the Director sends (begun with the artifact it is about: nothing
// goes before they send it). Presenter: the page reads the conversation (useCardArtifactTalk).
const { t } = useI18n();
defineProps<{ name: string; chat: Chat | null; now: number; archived?: boolean; busy: boolean; failure: string }>();
const open = defineModel<boolean>("open", { required: true });
const message = defineModel<string>("message", { required: true });
const files = defineModel<File[]>("files", { required: true });
defineEmits<{ tell: [] }>();
</script>

<template>
  <USlideover v-model:open="open" :title="t('card.author.discuss')" :description="name" :ui="{ content: 'card-author-talk', body: 'card-author-talk__body' }">
    <template #body>
      <BaseNotice v-if="archived" icon="i-lucide-moon" data-test="artifact-talk-archived">{{ t("card.author.archived") }}</BaseNotice>
      <SessionChat v-if="chat" :chat="chat" :session="name" :now="now">
        <template #footer>
          <BaseComposer v-model="message" v-model:files="files" surface="card-author" :busy="busy" :failure="failure" :label="t('card.author.tell')" data-test="artifact-talk-tell" @submit="$emit('tell')" />
        </template>
      </SessionChat>
      <BaseEmpty v-else data-test="artifact-talk-reading">{{ t("card.talk.reading") }}</BaseEmpty>
    </template>
  </USlideover>
</template>
