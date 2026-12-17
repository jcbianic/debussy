<script setup lang="ts">
// The region of a session's conversation (ADR 0104 D3), the one place the console reads one: given the id of the session, it reads it (`useSessionConversation`),
// draws what was said and done in it, run by run, and the field to say more, keeps the draft (one per session, and, for a session not yet born, one per `owner`: whoever speaks to it), says what is
// written and reads the session again, and renames it. What varies is `send(text, files)`, the route of the owner (whoever the conversation is with); without it, the
// message goes to the session's own. The owner keeps the choice of the thread (take one, begin one, close it) and draws its head in the slot `head` (who is spoken to,
// the session read, `retitle`, `busy`, `failure`); `retitled` tells it to read its own list again, `draft` whether a message is being written, `archived` whether the session read is one (a message wakes it). The default slot is what the owner puts above the thread (its bar, its
// context); `lead`, `during` and `beneath` are what it puts at the head of the thread, before the answer of a run and under what was said (they come with the `run`, and the `message`, of the place: the page says what it knows, the thread only where); `footer` is what it puts above the field (a note about what is written), in the thread and while nothing is read; `empty` is what is drawn while nothing is read (`reading`: a session is, but its read has not answered). `composer` is the field's words: its `surface`, its
// `dataTest` (the start has `<dataTest>-start`, and `message-start` without a composer), its `label` and `placeholder`, whether it offers files, and `prefill`, the text an empty draft starts with, or the one the last prefill left untouched (never over what is written). Without a `composer` the field is the session's own (`SessionComposer`: its message, its help says whether a run goes). The draft is kept for the life of the tab, not the region's (a panel closed keeps it).
// Attributes fall on the body, below the head.
import type { ComposerSurface } from "~/utils/reword";

defineOptions({ inheritAttrs: false });
const props = defineProps<{
  session: string;
  send?: (text: string, files: File[]) => Promise<unknown>;
  moved?: string;
  owner?: string;
  composer?: { surface: ComposerSurface; dataTest: string; about?: string; label?: string; placeholder?: string; files?: boolean; prefill?: string };
}>();
const emit = defineEmits<{ retitled: []; draft: [writing: boolean]; archived: [archived: boolean] }>();
const now = useNow();
const thread = ref<{ follow: () => void } | null>(null);
defineExpose({ follow: () => thread.value?.follow() });
const { data, chat, persona, live, text, files, sending, annotating, submit, retitle, refresh } = useSessionTalk(() => props.session, { send: () => props.send, files: () => !props.composer || !!props.composer.files, retitled: () => emit("retitled"), owner: () => props.owner });
const prefilled = useState(`conversation-prefill-${props.owner ?? props.session}`, () => "");   // the last prefill put in the field: while the field still holds it as it was, a new one replaces it
watch(() => props.composer?.prefill, (v) => { if (v && (!text.value || text.value === prefilled.value)) { text.value = v; prefilled.value = v; } }, { immediate: true });
watch(() => props.moved, (next, before) => { if (next !== before) void refresh(); });   // the owner knows the session moved (a message told, an ask answered)
watch(text, (v) => emit("draft", !!v.trim()), { immediate: true });
watch(() => !!data.value?.session.archived, (v) => emit("archived", v), { immediate: true });   // a message wakes an archived session: its owner may say so beside the panel
onBeforeUnmount(() => { emit("draft", false); emit("archived", false); });   // the owner's tab says « message en cours » while one is written
// The thread draws a field of its own where the start drew one: a field that had the focus when the read answered gives it to its successor.
const body = ref<HTMLElement | null>(null);
watch(() => !!chat.value, async () => {
  const had = !!body.value?.contains(document.activeElement) && document.activeElement instanceof HTMLTextAreaElement;
  await nextTick();
  if (had) body.value?.querySelector("textarea")?.focus({ preventScroll: true });
}, { flush: "pre" });
const who = computed(() => chat.value?.persona ?? persona.value);
// The whole text of a step, read on a click and nowhere else (T3): what the light view says of a step's sizes tells when a step read whole was read too soon (`useChatVerbatim`).
const verbatim = useChatVerbatim(() => props.session, () => chat.value);
const busy = computed(() => sending.busy.value || annotating.busy.value);
</script>

<template>
  <slot name="head" :persona="who" :session="data?.session ?? null" :retitle="retitle" :busy="busy" :failure="annotating.failure.value" />
  <div ref="body" v-bind="$attrs">
    <slot />
    <SessionChat v-if="session && chat" ref="thread" :chat="chat" :session="session" :now="now" :reads="verbatim.reads" @unfold="verbatim.read" @retry="verbatim.retry">
      <template v-if="$slots.tail" #tail><slot name="tail" :last="chat.last ?? null" /></template>
      <template v-if="$slots.lead" #lead><slot name="lead" /></template>
      <template v-if="$slots.during" #during="p"><slot name="during" v-bind="p" /></template>
      <template v-if="$slots.beneath" #beneath="p"><slot name="beneath" v-bind="p" /></template>
      <template #footer>
        <slot name="footer" />
        <slot name="field">
          <SessionConversationField v-model="text" v-model:files="files" :composer="composer" :live="live" :busy="sending.busy.value" :failure="sending.failure.value" @submit="submit" />
        </slot>
      </template>
    </SessionChat>
    <div v-else class="conversation__start" :data-test="`${composer?.dataTest ?? 'message'}-start`">
      <slot name="empty" :reading="!!session" />
      <slot name="footer" />
      <slot name="field">
        <SessionConversationField v-model="text" v-model:files="files" :composer="composer" :live="live" :busy="sending.busy.value" :failure="sending.failure.value" @submit="submit" />
      </slot>
    </div>
  </div>
</template>
