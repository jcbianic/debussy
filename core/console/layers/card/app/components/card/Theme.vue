<script setup lang="ts">
// A card's theme in its page's rail (ADR 0111): the theme, or « Sans thème », and a field to change it (Enter or the check sends; an
// emptied field takes the theme away); the board's themes are suggested in the field's list. A presenter: it emits `set`, the page sends it and says why when it was refused.
const { t } = useI18n();
const props = defineProps<{ theme: string; busy: boolean; failure: string; suggestions: string[] }>();
const listId = useId();   // the field's list of the board's themes
const emit = defineEmits<{ set: [theme: string] }>();
const draft = ref(props.theme);
watch(() => props.theme, (now) => { draft.value = now; });   // the card read again: what it holds now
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
      <input v-model="draft" type="text" maxlength="40" class="cardtheme__field" :list="suggestions.length ? listId : undefined" :aria-label="t('card.theme.field')" :disabled="busy" data-test="card-theme-field" @keydown.enter.prevent="typed">
      <datalist v-if="suggestions.length" :id="listId" data-test="card-theme-suggestions"><option v-for="s in suggestions" :key="s" :value="s" /></datalist>
      <UButton icon="i-lucide-check" size="xs" :aria-label="t('card.theme.save')" :disabled="busy" data-test="card-theme-save" @click="send" />
    </span>
    <span v-if="failure" class="cardtheme__failure" role="alert" data-test="card-theme-failure">{{ failure }}</span>
  </div>
</template>
