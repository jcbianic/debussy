<script setup lang="ts">
// The conversation with the author of a version, in a panel opened from the rail of its page: the Session layer's region reads its session and writes to it, and the
// field begins with `prefill`, the artifact it is about (nothing goes before the Director sends it; what they wrote is kept, even if the panel is closed).
const { t } = useI18n();
defineProps<{ name: string; session: string; prefill: string }>();
const open = defineModel<boolean>("open", { required: true });
defineEmits<{ archived: [archived: boolean] }>();
</script>

<template>
  <USlideover v-model:open="open" :title="t('card.author.discuss')" :description="name" :ui="{ content: 'card-author-talk', body: 'card-author-talk__body' }">
    <template #body>
      <SessionConversationRegion v-if="open" :session="session" :composer="{ surface: 'card-author', dataTest: 'artifact-talk-tell', label: t('card.author.tell'), files: true, prefill }" @archived="$emit('archived', $event)">
        <template #head="{ session: read }"><BaseNotice v-if="read?.archived" icon="i-lucide-moon" data-test="artifact-talk-archived">{{ t("card.author.archived") }}</BaseNotice></template>
        <template #empty><BaseEmpty data-test="artifact-talk-reading">{{ t("card.talk.reading") }}</BaseEmpty></template>
      </SessionConversationRegion>
    </template>
  </USlideover>
</template>
