<script setup lang="ts">
// Write and send: a card holding a row, [paperclip] [text area] [send], both buttons icons (`label` is their name); the last send's error
// above the card. The component's attributes go to the text area. `optional`: the
// text may be empty (the button still sends). Bound to `files` (v-model:files), it also takes files, by the paperclip, a drop or a paste
// (an image copied): they wait as chips on one scrolling line, each removable, and the button sends them alone. The area starts at one
// line and grows to five. Keys, the same everywhere: Enter sends and
// Shift+Enter breaks the line; Ctrl/Cmd+Enter always sends; on a touch screen Enter breaks the line, the button sends.
// `@` (an agent) or `#` (a card), typed at the start of a word, opens a list the shell provides (MENTIONS), in the top layer (`popover="manual"`: no frame cuts it) above the card, or below it when there is no room above (`mentionsPlace`): arrows move in it, Enter or Tab
// chooses, Escape closes it.
// `mode`: "conversation" (the default) is what is above; "form" is the same field inside a form (a brief, a verdict's note, a review comment):
// the root is a div (no form in a form), no send button, Enter breaks the line, Ctrl/Cmd+Enter emits `submit`, which each form wires to its own validation. Choosing replaces the sign and what followed with the precise id: the sign only opened the list.
// `surface` (required: the word of the place the text is written, `utils/reword.ts`) and `about` (what it points at, `card:12`) tell an agent where a draft comes from.
// « Reformuler » (ADR 0081), when the shell provides REWORD and the text is not empty: an agent proposes, the Director decides. The area is frozen, with « Annuler », while it works
// or a barrier holds it; a proposal is shown under the original, to accept (the text is replaced, Ctrl/Cmd+Z puts the original back while the text is as accepted) or reject (Escape too);
// nothing is sent meanwhile; the files do not move. A failure says why and leaves the draft as it was.
// It tells an extension's console layer, if one listens (ADR 0086, `emitConsoleEvent`), where and how a draft ended: sent, rewording asked, rewording accepted, with the
// surface (also on the root, `data-surface`) and the number of files waiting; never the text, nor its length.
// `focus()` (exposed) puts the caret at the end of the text; an `aria-describedby` given joins the hint's id instead of replacing it.
defineOptions({ inheritAttrs: false });
const props = withDefaults(defineProps<{ placeholder?: string; busy?: boolean; failure?: string; label?: string; icon?: string; optional?: boolean; mode?: "conversation" | "form"; surface: ComposerSurface; about?: string }>(),
  { placeholder: "", busy: false, failure: "", label: undefined, icon: "i-lucide-send", optional: false, mode: "conversation", about: "" });
const inForm = computed(() => props.mode === "form");
const text = defineModel<string>({ required: true });
const { t } = useI18n();
const tongue = useTongue();
const sendLabel = computed(() => props.label ?? t("shell.composer.send"));
const files = defineModel<File[] | undefined>("files", { default: undefined });
const emit = defineEmits<{ submit: [] }>();
const picker = ref<HTMLInputElement | null>(null);
const add = (more: Iterable<File> | null | undefined) => { if (files.value && more) files.value = [...files.value, ...more]; };
const onPick = (e: Event) => { const input = e.target as HTMLInputElement; add(input.files); input.value = ""; };
const onPaste = (e: ClipboardEvent) => { const pasted = [...(e.clipboardData?.files ?? [])]; if (files.value && pasted.length) { e.preventDefault(); add(pasted); } };
const over = ref(false);   // a file is above: the form says it takes it
const onDrop = (e: DragEvent) => { over.value = false; if (files.value) add(e.dataTransfer?.files); };
const canSend = computed(() => props.optional || !!text.value.trim() || !!files.value?.length);
const reword = inject(REWORD, null);
const rewording = ref("");   // the session of the rewording asked here
const waiting = ref(false);   // the request is on its way
const refused = ref("");   // why the request was refused
const proposal = computed(() => (reword && rewording.value ? reword.seen[rewording.value] : undefined));
const going = computed(() => rewordGoes(proposal.value));
const proposing = computed(() => proposal.value?.state === "done");
const locked = computed(() => waiting.value || going.value || proposing.value);   // the field is frozen and nothing is sent
const reason = computed(() => refused.value || (proposal.value && proposal.value.state !== "done" ? proposal.value.why : ""));
const accepted = ref<{ original: string; text: string } | null>(null);   // what Ctrl/Cmd+Z puts back
const drop = () => { if (reword && rewording.value) reword.forget(rewording.value); rewording.value = ""; };
const say = (outcome: "sent" | "reword-asked" | "reword-accepted") => emitConsoleEvent({ type: "compose", surface: props.surface, outcome, files: files.value?.length ?? 0 });
const reformulate = async () => {
  if (!reword) return;
  say("reword-asked");
  drop(); refused.value = ""; waiting.value = true;
  try { rewording.value = await reword.ask({ draft: text.value, surface: props.surface, about: props.about }); }
  catch (e) { refused.value = errorText(e, tongue.value); }
  finally { waiting.value = false; }
};
const cancel = async () => { const s = rewording.value; rewording.value = ""; if (reword && s) await reword.cancel(s).catch(() => {}); };
const accept = () => { const p = proposal.value; if (!p) return; accepted.value = { original: text.value, text: p.text }; text.value = p.text; drop(); say("reword-accepted"); };
// Escape rejects a proposal, wherever the focus is. A dialog closes on Escape from a listener of the document, in capture: the window's, which comes first, takes the key.
const onEscape = (e: KeyboardEvent) => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); drop(); } };
watch(proposing, (on) => { if (on) window.addEventListener("keydown", onEscape, true); else window.removeEventListener("keydown", onEscape, true); });
onBeforeUnmount(() => window.removeEventListener("keydown", onEscape, true));
// One way to send, for the form and for the keys: nothing leaves while the field is frozen, busy, or has nothing to send (a form's field sends what it holds).
const send = () => { if (locked.value || props.busy || !(inForm.value || canSend.value)) return; emit("submit"); say("sent"); };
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
const card = useTemplateRef<HTMLElement>("card");
const list = useTemplateRef<HTMLElement>("list");
// The list, placed at the card by the window's measure: replaced as it changes, and as the window or any scroller moves.
function place(e?: Event) {
  if (e?.target === list.value) return;   // the list's own scroll: placing it again would put its scroll back
  const ul = list.value, box = card.value?.getBoundingClientRect();
  if (!ul || !box) return;
  ul.style.maxHeight = ""; ul.style.maxWidth = "";   // measured at its natural size, not as last held
  const css = getComputedStyle(ul);   // the style's own caps (base.css): the inline ones only ever tighten them
  const p = mentionsPlace(box, { width: ul.offsetWidth, height: ul.offsetHeight }, { width: innerWidth, height: innerHeight });
  ul.style.left = `${p.left}px`;
  ul.style.top = p.top === undefined ? "" : `${p.top}px`;
  ul.style.bottom = p.bottom === undefined ? "" : `${p.bottom}px`;
  ul.style.maxHeight = `${Math.min(p.maxHeight, parseFloat(css.maxHeight) || Infinity)}px`;
  ul.style.maxWidth = `${Math.min(p.maxWidth, parseFloat(css.maxWidth) || Infinity)}px`;
}
watch(items, async (now, was) => {
  if (!now.length) return;
  await nextTick();
  if (!was.length) list.value?.showPopover?.();   // the list is born with each opening
  place();
}, { flush: "post" });
watch(() => items.value.length > 0, (open) => {
  const on = open ? "addEventListener" : "removeEventListener";
  window[on]("resize", place); window[on]("scroll", place, true);
});
onBeforeUnmount(() => { window.removeEventListener("resize", place); window.removeEventListener("scroll", place, true); });
const hint = useId();
const attrs = useAttrs();
const describedby = computed(() => [attrs["aria-describedby"], fine.value ? hint : undefined].filter(Boolean).join(" ") || undefined);
const root = ref<HTMLElement | null>(null);
const focus = () => { const el = root.value?.querySelector("textarea"); if (!el) return; el.focus(); el.setSelectionRange(el.value.length, el.value.length); };
defineExpose({ focus });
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
  if (chord && !e.shiftKey && e.key.toLowerCase() === "z" && accepted.value && text.value === accepted.value.text) {   // the native history does not know the replacement
    e.preventDefault(); text.value = accepted.value.original; accepted.value = null; return;
  }
  if (e.key !== "Enter" || e.shiftKey || e.isComposing || e.keyCode === 229 || (!chord && (inForm.value || !fine.value))) return;   // 229: a word being composed
  e.preventDefault();   // sent or not, the key adds no line
  if (!e.repeat) send();   // a key held down sends once
};
</script>

<template>
  <component :is="inForm ? 'div' : 'form'" ref="root" class="composer" :data-mode="mode" data-test="composer" :data-surface="surface" :data-drop="(over && files) || undefined" @submit.prevent="send" @paste="onPaste" @dragover.prevent="over = true" @dragleave="over = false" @drop.prevent="onDrop">
    <BaseNotice v-if="failure" tone="bad">{{ failure }}</BaseNotice>
    <BaseNotice v-if="reason" :tone="going ? 'warn' : 'bad'" data-test="reword-why">{{ reason }}</BaseNotice>
    <div ref="card" class="composer__card">
      <div v-if="files?.length" class="composer__files">
        <BasePill v-for="(f, i) in files" :key="i" outline data-test="chip">
          {{ f.name }}
          <UButton size="xs" color="neutral" variant="link" icon="i-lucide-x" :aria-label="t('shell.composer.remove', { name: f.name })" data-test="chip-remove" @click="files = files.filter((_, j) => j !== i)" />
        </BasePill>
      </div>
      <div class="composer__row">
        <template v-if="files">
          <UButton class="composer__icon" color="neutral" variant="ghost" icon="i-lucide-paperclip" :aria-label="t('shell.composer.attach')" :title="t('shell.composer.attach')" data-test="attach" @click="picker?.click()" />
          <input ref="picker" type="file" multiple hidden data-test="picker" @change="onPick">
        </template>
        <UTextarea v-model="text" class="composer__area" variant="none" autoresize :maxrows="5" :rows="1" :placeholder="placeholder" :readonly="locked" :aria-keyshortcuts="fine && !inForm ? 'Enter Control+Enter Meta+Enter' : 'Control+Enter Meta+Enter'" v-bind="$attrs" :aria-describedby="describedby" @keydown="onKeydown" @input="look" @click="look" @blur="close" />
        <UButton v-if="!inForm" class="composer__icon composer__send" type="submit" :icon="icon" :aria-label="sendLabel" :title="sendLabel" :loading="busy" :disabled="!canSend || locked" />
      </div>
      <div v-if="proposal && proposing" class="composer__proposal" role="region" :aria-label="t('shell.composer.proposal')" data-test="reword-proposal">
        <p class="composer__proposed">{{ proposal.text }}</p>
        <div class="composer__verdict">
          <UButton size="xs" icon="i-lucide-check" data-test="reword-accept" @click="accept">{{ t('shell.composer.accept') }}</UButton>
          <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-x" data-test="reword-reject" @click="drop">{{ t('shell.composer.reject') }}</UButton>
        </div>
      </div>
      <ul v-if="items.length" ref="list" class="composer__mentions" popover="manual" role="listbox" data-test="mentions">
        <li v-for="(m, i) in items" :key="m.id" role="option" :aria-selected="i === at" :data-active="i === at || undefined" data-test="mention" @mousedown.prevent="choose(m)">{{ m.label }}</li>
      </ul>
    </div>
    <div v-if="fine || reword" class="composer__foot">
      <small v-if="fine" :id="hint" class="composer__hint" data-test="composer-hint">{{ inForm ? t('shell.composer.formHint') : t('shell.composer.hint') }}</small>
      <UButton v-if="reword && going" size="xs" color="neutral" variant="ghost" icon="i-lucide-square" data-test="reword-cancel" @click="cancel">{{ t('shell.composer.cancel') }}</UButton>
      <UButton v-else-if="reword && !locked" class="composer__reword" size="xs" color="neutral" variant="ghost" icon="i-lucide-wand-sparkles" :disabled="!text.trim()" data-test="reword" @click="reformulate">{{ t('shell.composer.reword') }}</UButton>
    </div>
  </component>
</template>
