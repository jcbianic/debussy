<script setup lang="ts">
// A name changed where it is read (cards, lots): what is at rest (the slot) and its pencil, or a field with its two buttons.
// It closes once the send went through (`busy` over with no `failure`) and stays open, with its why, when it did not. Presenter: the parent does the renaming.
const props = withDefaults(defineProps<{ value: string; busy: boolean; failure: string; words: { rename: string; field: string; save: string; cancel: string }; dataTest: string; maxlength?: number; editable?: boolean }>(), { editable: true, maxlength: undefined });
const editing = defineModel<boolean>("editing", { default: false });
const emit = defineEmits<{ rename: [value: string] }>();
const root = ref<HTMLElement | null>(null);
const editor = ref<HTMLElement | null>(null);
const pencil = ref<HTMLButtonElement | null>(null);
const field = ref<HTMLInputElement | null>(null);
const draft = ref("");
const refused = ref(false);

async function open() {
  draft.value = props.value;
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
  const value = draft.value.trim();
  if (props.busy) return;
  if (!value || value === props.value) void close();
  else emit("rename", value);
}
/** Leaving the editor cancels; moving from the field to its own buttons does not, nor does it while a send goes. The pencil, removed as the editor opens, loses its focus too: that is no leaving. */
function left(e: FocusEvent) {
  if (props.busy || !editor.value?.contains(e.target as Node) || (e.relatedTarget instanceof Node && root.value?.contains(e.relatedTarget))) return;
  editing.value = false;
}
const typed = (e: KeyboardEvent, act: () => void) => { if (!e.isComposing) act(); };

watch(() => props.busy, async (now, before) => {
  if (!before || now || !editing.value) return;
  if (!props.failure) return void close();
  refused.value = true;
  await nextTick();
  field.value?.focus();
});
watch(() => props.editable, (now) => { if (!now) editing.value = false; });
</script>

<template>
  <span ref="root" class="base-rename" @focusout="left">
    <span v-if="editing" ref="editor" class="base-rename__editor">
      <input
        ref="field" v-model="draft" type="text" :maxlength="maxlength" class="base-rename__field" :aria-label="words.field" :disabled="busy" :data-test="`${dataTest}-field`"
        @keydown.enter.prevent="typed($event, send)" @keydown.esc.prevent.stop="typed($event, close)"
      >
      <UButton icon="i-lucide-check" size="xs" :aria-label="words.save" :disabled="busy" :data-test="`${dataTest}-save`" @mousedown.prevent @click="send" />
      <UButton icon="i-lucide-x" size="xs" color="neutral" variant="ghost" :aria-label="words.cancel" :disabled="busy" :data-test="`${dataTest}-cancel`" @mousedown.prevent @click="close" />
      <span v-if="failure && refused" class="base-rename__why" role="alert">{{ failure }}</span>
    </span>
    <template v-else>
      <slot />
      <button v-if="editable" ref="pencil" type="button" class="base-rename__edit" :aria-label="words.rename" :data-test="`${dataTest}-edit`" @click="open">
        <UIcon name="i-lucide-pencil" aria-hidden="true" />
      </button>
    </template>
  </span>
</template>
