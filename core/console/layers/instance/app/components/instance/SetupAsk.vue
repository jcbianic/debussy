<script setup lang="ts">
// The way into the conversation with the steward (ADR 0117 D5): the composer opens under the button, with the focus and a request already
// written that names the Product, a few suggestions to add to it, and a line that says what happens on sending. Escape closes it and sends nothing. A presenter.
defineProps<{ busy: boolean; failure: string }>();
const draft = defineModel<string>({ required: true });
const files = defineModel<File[]>("files", { required: true });
defineEmits<{ ask: []; close: [] }>();
const { t } = useI18n();
const composer = ref<{ focus: () => void } | null>(null);
onMounted(() => composer.value?.focus());
const SUGGESTIONS = [tk("instance.setup.ask.alone"), tk("instance.setup.ask.review"), tk("instance.setup.ask.light")];
const label = useLabel();
const add = (text: string) => { draft.value = `${draft.value.trimEnd()} ${text}`.trimStart(); };
</script>

<template>
  <div class="setup-ask" data-test="setup-ask" @keydown.esc="$emit('close')">
    <BaseComposer ref="composer" v-model="draft" v-model:files="files" surface="instance-steward" :busy="busy" :failure="failure" icon="i-lucide-sparkles" :label="t('instance.setup.ask.send')"
                  :placeholder="t('instance.setup.ask.placeholder')" :aria-label="t('instance.setup.ask.aria')" data-test="setup-ask-composer" @submit="$emit('ask')" />
    <div class="setup-ask__sugg" role="group" :aria-label="t('instance.setup.ask.suggestions')">
      <UButton v-for="s in SUGGESTIONS" :key="s" size="xs" color="neutral" variant="soft" :label="label(s)" data-test="setup-suggestion" @click="add(label(s))" />
      <UButton size="xs" color="neutral" variant="ghost" :label="t('instance.setup.ask.close')" data-test="setup-ask-close" @click="$emit('close')" />
    </div>
    <p class="setup-ask__hint" data-test="setup-ask-hint">{{ t("instance.setup.ask.hint") }}</p>
  </div>
</template>
