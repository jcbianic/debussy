<script setup lang="ts">
// A name changed where it is read (cards, lots): what is at rest (the slot) and its pencil, or a field with its two buttons.
// With `refuse`, the text is judged as it is typed: its why under the field, ✓ off; `max` counts the characters. It closes once the send went through (`busy` over with no `failure`) and stays open, with its why, when it did not. Presenter: the parent does the renaming.
const props = withDefaults(defineProps<{ value: string; busy: boolean; failure: string; words: { rename: string; field: string; save: string; cancel: string }; dataTest: string; maxlength?: number; editable?: boolean; disabled?: boolean; max?: number; refuse?: (text: string) => string; tidy?: (text: string) => string }>(), { editable: true, maxlength: undefined, max: undefined, refuse: undefined, tidy: (text: string) => text.trim() });
const editing = defineModel<boolean>("editing", { default: false });
const emit = defineEmits<{ rename: [value: string] }>();
const root = ref<HTMLElement | null>(null);
const editor = ref<HTMLElement | null>(null);
const pencil = ref<HTMLButtonElement | null>(null);
const field = ref<HTMLInputElement | null>(null);
const draft = ref("");
const refused = ref(false);
const tried = ref(false);
const id = useId();
const length = computed(() => [...props.tidy(draft.value)].length);
// An empty text is said only once it was sent: a field just cleared to be typed over is no mistake yet. Nothing is judged while it goes: the name read back is its own.
const why = computed(() => (props.refuse && !props.busy && (tried.value || props.tidy(draft.value)) ? props.refuse(draft.value) : "") || (refused.value ? props.failure : ""));
const off = computed(() => props.busy || (!!props.refuse && (!!why.value || !props.tidy(draft.value))));
/** What was refused no longer stands once the text is typed over, where the text is judged. */
const typing = () => { tried.value = false; if (props.refuse) refused.value = false; };

async function open() {
  draft.value = props.value;
  refused.value = false;
  tried.value = false;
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
  const value = props.tidy(draft.value);
  if (props.busy) return;
  if (value === props.value || (!value && !props.refuse)) return void close();
  if (props.refuse?.(draft.value)) tried.value = true;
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
      <span class="base-rename__box" :data-counted="max ? '' : undefined" :data-bad="why ? '' : undefined">
        <input
          ref="field" v-model="draft" type="text" :maxlength="maxlength" class="base-rename__field" :aria-label="words.field" :aria-invalid="why ? true : undefined" :aria-describedby="why ? id : undefined" :disabled="busy" :data-test="`${dataTest}-field`"
          spellcheck="false" autocomplete="off" @input="typing" @keydown.enter.prevent="typed($event, send)" @keydown.esc.prevent.stop="typed($event, close)"
        >
        <span v-if="max" class="base-rename__count" :data-long="length > max ? '' : undefined" :data-test="`${dataTest}-count`">{{ length }}/{{ max }}</span>
      </span>
      <UButton icon="i-lucide-check" size="xs" :aria-label="words.save" :loading="busy && !!refuse" :disabled="off" :data-test="`${dataTest}-save`" @mousedown.prevent @click="send" />
      <UButton icon="i-lucide-x" size="xs" color="neutral" variant="ghost" :aria-label="words.cancel" :disabled="busy" :data-test="`${dataTest}-cancel`" @mousedown.prevent @click="close" />
      <span v-if="why" :id="id" class="base-rename__why" role="alert"><UIcon v-if="refuse" name="i-lucide-circle-alert" aria-hidden="true" />{{ why }}</span>
    </span>
    <template v-else>
      <slot />
      <button v-if="editable" ref="pencil" type="button" class="base-rename__edit" :aria-label="words.rename" :disabled="disabled" :data-test="`${dataTest}-edit`" @click="open">
        <UIcon name="i-lucide-pencil" aria-hidden="true" />
      </button>
    </template>
  </span>
</template>
