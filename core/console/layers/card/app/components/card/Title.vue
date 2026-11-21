<script setup lang="ts">
// A card's title in its page's header, and the way to change it in place: a pencil, then a field. Enter (or the check) sends the
// title; Escape, the cross or leaving the field leaves it as it was. It closes once the send went through (`busy` over with no
// `failure`) and stays open, with its why, when it did not. A presenter: the page does the renaming.
const { t } = useI18n();
const props = defineProps<{ title: string; editable: boolean; busy: boolean; failure: string; provisional?: boolean }>();
const emit = defineEmits<{ rename: [title: string] }>();
const root = ref<HTMLElement | null>(null);
const editor = ref<HTMLElement | null>(null);
const pencil = ref<HTMLButtonElement | null>(null);
const field = ref<HTMLInputElement | null>(null);
const editing = ref(false);
const draft = ref("");
const refused = ref(false);   // the why on show is that of the send this editor made: the page keeps it until the next send

async function open() {
  draft.value = props.title;
  refused.value = false;
  editing.value = true;
  await nextTick();
  field.value?.focus();
  field.value?.select();
}
async function close() {
  editing.value = false;
  await nextTick();
  pencil.value?.focus();
}
function send() {
  const title = draft.value.trim();
  if (props.busy) return;
  if (!title || title === props.title) void close();
  else emit("rename", title);
}
/** Leaving the editor cancels; moving from the field to its own buttons does not, nor does it while a send goes. The pencil, removed
 *  as the editor opens, loses its focus too: that is no leaving. */
function left(e: FocusEvent) {
  if (props.busy || !editor.value?.contains(e.target as Node) || (e.relatedTarget instanceof Node && root.value?.contains(e.relatedTarget))) return;
  editing.value = false;
}
const typed = (e: KeyboardEvent, act: () => void) => { if (!e.isComposing) act(); };

watch(() => props.busy, async (now, before) => {
  if (!before || now || !editing.value) return;
  if (!props.failure) return void close();
  refused.value = true;
  await nextTick();   // the field was off while it went, and lost the focus: it takes it back, to correct the title
  field.value?.focus();
});
watch(() => props.editable, (now) => { if (!now) editing.value = false; });
</script>

<template>
  <span ref="root" class="card-title" :data-provisional="provisional || undefined" @focusout="left">
    <span v-if="editing" ref="editor" class="card-title__editor">
      <input
        ref="field" v-model="draft" type="text" maxlength="120" class="card-title__field" :aria-label="t('card.rename.field')" :disabled="busy" data-test="card-title-field"
        @keydown.enter.prevent="typed($event, send)" @keydown.esc.prevent.stop="typed($event, close)"
      >
      <UButton icon="i-lucide-check" size="xs" :aria-label="t('card.rename.save')" :disabled="busy" data-test="card-title-save" @mousedown.prevent @click="send" />
      <UButton icon="i-lucide-x" size="xs" color="neutral" variant="ghost" :aria-label="t('card.cancel')" :disabled="busy" data-test="card-title-cancel" @mousedown.prevent @click="close" />
      <span v-if="failure && refused" class="card-title__why" role="alert">{{ failure }}</span>
    </span>
    <template v-else>
      <span class="card-title__text" :title="title" data-test="card-title">{{ title }}</span>
      <button v-if="editable" ref="pencil" type="button" class="card-title__edit" :aria-label="t('card.rename.rename')" data-test="card-title-edit" @click="open">
        <UIcon name="i-lucide-pencil" aria-hidden="true" />
      </button>
    </template>
  </span>
</template>
