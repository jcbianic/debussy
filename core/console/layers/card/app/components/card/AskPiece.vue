<script setup lang="ts">
// A wish, asked from the bar of the artifacts (536): a button (the hand on a piece expected, the type's icon on the tray) that opens a one-line note under the focus; Enter sends it (empty too: the note is optional),
// Escape closes it and sends nothing. `busy`: the answer is awaited, the icon breathes; `failure`: what the gateway refused, written under it. Presenter: the page asks (`ask`), it knows no card.
const props = defineProps<{ label: string; icon: string; busy?: boolean; failure?: string }>();
const emit = defineEmits<{ ask: [note: string] }>();
const { t } = useI18n();
const open = ref(false);
const note = ref("");
const field = useTemplateRef<{ focus: () => void }>("field");
const name = computed(() => t("card.bar.ask", { label: props.label }));
watch(open, (now) => { if (now) nextTick(() => field.value?.focus?.()); else note.value = ""; });
function send() { emit("ask", note.value.trim()); open.value = false; }
</script>

<template>
  <span class="card-wish" data-test="card-ask-piece">
    <UPopover v-model:open="open" :content="{ side: 'bottom', align: 'start' }" :ui="{ content: 'card-wish__pop' }">
      <button type="button" class="card-wish__hand" :aria-label="name" :title="name" :data-busy="busy || undefined" :disabled="busy" data-test="card-ask"><UIcon :name="icon" /></button>
      <template #content>
        <div class="card-wish__note" @keydown.esc.stop="open = false">
          <BaseComposer ref="field" v-model="note" surface="card-brief" optional :label="name" :placeholder="t('card.bar.askNote')" data-test="card-ask-note" @submit="send" />
        </div>
      </template>
    </UPopover>
    <small v-if="failure" class="card-wish__failure" role="alert" data-test="card-ask-failure">{{ failure }}</small>
  </span>
</template>
