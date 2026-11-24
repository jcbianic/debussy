<script setup lang="ts">
// A party's conversation joined from the star, in the right column: its name, the link to its session's page, × and, below, what was said and
// done in the session of its latest run with the message the Director writes to it in the foot. Presenter: the page reads (useCardJoin).
defineProps<{ name: string; session: string; chat: Chat | null; now: number; live: boolean; archived?: boolean; replay?: boolean; busy: boolean; failure: string }>();
const message = defineModel<string>("message", { required: true });
const files = defineModel<File[]>("files", { required: true });
const { t } = useI18n();
const emit = defineEmits<{ close: []; tell: [] }>();
const panel = ref<HTMLElement | null>(null);
// Escape closes the panel unless a field of the composer took it first (its @/# list, a proposal to reword), and stops there.
const onKey = (e: KeyboardEvent) => { if (e.key === "Escape" && !e.defaultPrevented) { e.stopPropagation(); emit("close"); } };
// The focus goes to the composer on opening, but not on a touch screen, where the keyboard would hide the conversation.
onMounted(() => {
  if (typeof matchMedia === "function" && matchMedia("(pointer: coarse)").matches) return;
  panel.value?.querySelector<HTMLElement>("textarea")?.focus({ preventScroll: true });
});
</script>

<template>
  <aside ref="panel" class="linkpanel card-join" :aria-label="t('card.join.label', { name })" data-test="relations-join-panel" @keydown="onKey">
    <header class="linkpanel__head">
      <div class="linkpanel__title"><b data-test="join-name">{{ name }}</b><span v-if="replay" class="card-join__now" data-test="join-now">{{ t("card.join.now") }}</span></div>
      <UButton :to="sessionPath({ id: session })" size="xs" variant="ghost" color="neutral" icon="i-lucide-arrow-up-right" :label="t('card.talk.page')" data-test="join-page" />
      <button class="linkpanel__close" type="button" :aria-label="t('card.join.close')" data-test="join-close" @click="$emit('close')">×</button>
    </header>
    <BaseNotice v-if="archived" icon="i-lucide-moon" data-test="join-archived">{{ t("card.author.archived") }}</BaseNotice>
    <SessionChat v-if="chat" :chat="chat" :session="name" :now="now">
      <template #footer>
        <SessionComposer v-model="message" v-model:files="files" :live="live" :busy="busy" :failure="failure" @submit="$emit('tell')" />
      </template>
    </SessionChat>
    <BaseEmpty v-else data-test="join-reading">{{ t("card.talk.reading") }}</BaseEmpty>
  </aside>
</template>
