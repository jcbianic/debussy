<script setup lang="ts">
// Write and send: a card holding a row, [paperclip] [text area] [send], both buttons icons (`label` is their name); the last send's error
// above the card. The component's attributes go to the text area. `optional`: the
// text may be empty (the button still sends). Bound to `files` (v-model:files), it also takes files, by the paperclip, a drop or a paste
// (an image copied): they wait as chips on one scrolling line, each removable, and the button sends them alone. The area starts at one
// line and grows to five. Keys, the same everywhere: Enter sends and
// Shift+Enter breaks the line; Ctrl/Cmd+Enter always sends; on a touch screen Enter breaks the line, the button sends.
// `@` (an agent) or `#` (a card), typed at the start of a word, opens a list upward the shell provides (MENTIONS): arrows move in it, Enter or Tab
// chooses, Escape closes it.
// `mode`: "conversation" (the default) is what is above; "form" is the same field inside a form (a brief, a verdict's note, a review comment):
// the root is a div (no form in a form), no send button, Enter breaks the line, Ctrl/Cmd+Enter emits `submit`, which each form wires to its own validation. Choosing replaces the sign and what followed with the precise id: the sign only opened the list.
defineOptions({ inheritAttrs: false });
const props = withDefaults(defineProps<{ placeholder?: string; busy?: boolean; failure?: string; label?: string; icon?: string; optional?: boolean; mode?: "conversation" | "form" }>(),
  { placeholder: "", busy: false, failure: "", label: "Envoyer", icon: "i-lucide-send", optional: false, mode: "conversation" });
const inForm = computed(() => props.mode === "form");
const text = defineModel<string>({ required: true });
const files = defineModel<File[] | undefined>("files", { default: undefined });
const emit = defineEmits<{ submit: [] }>();
const picker = ref<HTMLInputElement | null>(null);
const add = (more: Iterable<File> | null | undefined) => { if (files.value && more) files.value = [...files.value, ...more]; };
const onPick = (e: Event) => { const input = e.target as HTMLInputElement; add(input.files); input.value = ""; };
const onPaste = (e: ClipboardEvent) => { const pasted = [...(e.clipboardData?.files ?? [])]; if (files.value && pasted.length) { e.preventDefault(); add(pasted); } };
const over = ref(false);   // a file is above: the form says it takes it
const onDrop = (e: DragEvent) => { over.value = false; if (files.value) add(e.dataTransfer?.files); };
const canSend = computed(() => props.optional || !!text.value.trim() || !!files.value?.length);
const source = inject(MENTIONS, null);
const area = ref<HTMLTextAreaElement | null>(null);   // the text area, known by the events it sends
const mention = ref<{ trigger: MentionTrigger; start: number; caret: number } | null>(null);
const items = ref<Mention[]>([]);
const at = ref(0);   // the suggestion the keys are on
let asked = 0;   // an answer that comes after a newer question is dropped
const close = () => { asked++; mention.value = null; items.value = []; };
const look = async (e: Event) => {
  area.value = e.target as HTMLTextAreaElement;
  const found = source ? mentionAt(area.value.value, area.value.selectionStart) : null;
  if (!found || !source) return close();
  const n = ++asked;
  const list = await source(found.trigger, found.query);
  if (n !== asked) return;
  mention.value = { trigger: found.trigger, start: found.start, caret: found.start + found.query.length + 1 };
  items.value = list;
  at.value = 0;
};
const choose = async (m: Mention) => {
  const el = area.value; const open = mention.value;
  if (!el || !open) return;
  const done = mentioned(text.value, open.start, open.caret, m.insert);
  close();
  text.value = done.text;
  await nextTick();
  el.focus(); el.setSelectionRange(done.caret, done.caret);
};
const hint = useId();
const fine = ref(false);   // a precise pointer (a mouse, a physical keyboard): read once mounted, never on the server
onMounted(() => { fine.value = window.matchMedia?.("(pointer: fine)").matches ?? true; });
const onKeydown = (e: KeyboardEvent) => {
  if (items.value.length && !e.isComposing) {
    const move = { ArrowDown: 1, ArrowUp: items.value.length - 1 }[e.key];
    if (move !== undefined) { e.preventDefault(); at.value = (at.value + move) % items.value.length; return; }
    if (e.key === "Enter" || e.key === "Tab") { e.preventDefault(); void choose(items.value[at.value]!); return; }
    if (e.key === "Escape") { e.preventDefault(); return close(); }
  }
  const chord = e.ctrlKey || e.metaKey;
  if (e.key !== "Enter" || e.shiftKey || e.isComposing || e.keyCode === 229 || (!chord && (inForm.value || !fine.value))) return;   // 229: a word being composed
  e.preventDefault();   // sent or not, the key adds no line
  if ((inForm.value || canSend.value) && !props.busy && !e.repeat) emit("submit");   // a key held down sends once
};
</script>

<template>
  <component :is="inForm ? 'div' : 'form'" class="composer" :data-mode="mode" data-test="composer" :data-drop="(over && files) || undefined" @submit.prevent="$emit('submit')" @paste="onPaste" @dragover.prevent="over = true" @dragleave="over = false" @drop.prevent="onDrop">
    <BaseNotice v-if="failure" tone="bad">{{ failure }}</BaseNotice>
    <div class="composer__card">
      <div v-if="files?.length" class="composer__files">
        <BasePill v-for="(f, i) in files" :key="i" outline data-test="chip">
          {{ f.name }}
          <UButton size="xs" color="neutral" variant="link" icon="i-lucide-x" :aria-label="`Retirer ${f.name}`" data-test="chip-remove" @click="files = files.filter((_, j) => j !== i)" />
        </BasePill>
      </div>
      <div class="composer__row">
        <template v-if="files">
          <UButton class="composer__icon" color="neutral" variant="ghost" icon="i-lucide-paperclip" aria-label="Joindre un fichier" title="Joindre un fichier" data-test="attach" @click="picker?.click()" />
          <input ref="picker" type="file" multiple hidden data-test="picker" @change="onPick">
        </template>
        <UTextarea v-model="text" class="composer__area" variant="none" autoresize :maxrows="5" :rows="1" :placeholder="placeholder" :aria-describedby="fine ? hint : undefined" :aria-keyshortcuts="fine && !inForm ? 'Enter Control+Enter Meta+Enter' : 'Control+Enter Meta+Enter'" v-bind="$attrs" @keydown="onKeydown" @input="look" @click="look" @blur="close" />
        <UButton v-if="!inForm" class="composer__icon composer__send" type="submit" :icon="icon" :aria-label="label" :title="label" :loading="busy" :disabled="!canSend" />
      </div>
      <ul v-if="items.length" class="composer__mentions" role="listbox" data-test="mentions">
        <li v-for="(m, i) in items" :key="m.id" role="option" :aria-selected="i === at" :data-active="i === at || undefined" data-test="mention" @mousedown.prevent="choose(m)">{{ m.label }}</li>
      </ul>
    </div>
    <small v-if="fine" :id="hint" class="composer__hint" data-test="composer-hint">{{ inForm ? "⌘/Ctrl+Entrée valide · Entrée : nouvelle ligne" : "Entrée envoie · Maj+Entrée : nouvelle ligne" }}</small>
  </component>
</template>
