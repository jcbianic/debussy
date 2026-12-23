<script setup lang="ts">
// Presenter (ADR 0111): it emits `suggest` as the field is entered, for the suggestions to be read, and `set`; the page sends it and says why when it was refused.
const { t } = useI18n();
const props = defineProps<{ theme: string; busy: boolean; failure: string; suggestions: string[] }>();
const listId = useId();
const emit = defineEmits<{ set: [theme: string]; suggest: [] }>();
const draft = ref(props.theme);
watch(() => props.theme, (now) => { draft.value = now; });
function send() {
  const theme = draft.value.trim();
  if (!props.busy && theme !== props.theme) emit("set", theme);
}
const typed = (e: KeyboardEvent) => { if (!e.isComposing) send(); };
</script>

<template>
  <div class="cardtheme">
    <span class="cardtheme__theme" :data-none="!theme || undefined" data-test="card-theme">{{ theme || t("card.theme.none") }}</span>
    <span class="cardtheme__edit">
      <input v-model="draft" type="text" maxlength="40" class="cardtheme__field" :list="suggestions.length ? listId : undefined" :aria-label="t('card.theme.field')" :disabled="busy" data-test="card-theme-field" @focus="emit('suggest')" @keydown.enter.prevent="typed">
      <datalist v-if="suggestions.length" :id="listId" data-test="card-theme-suggestions"><option v-for="s in suggestions" :key="s" :value="s" /></datalist>
      <UButton icon="i-lucide-check" size="xs" :aria-label="t('card.theme.save')" :disabled="busy" data-test="card-theme-save" @click="send" />
    </span>
    <span v-if="failure" class="cardtheme__failure" role="alert" data-test="card-theme-failure">{{ failure }}</span>
  </div>
</template>
