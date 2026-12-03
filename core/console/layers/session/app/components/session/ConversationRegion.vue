<script setup lang="ts">
// The region of a session's conversation (ADR 0104 D3), the one place the console reads one: given the id of the session, it reads it (`useSessionConversation`),
// draws what was said and done in it, run by run, and the field to say more, keeps the draft (one per session, and, for a session not yet born, one per `owner`: whoever speaks to it), says what is
// written and reads the session again, and renames it. What varies is `send(text, files)`, the route of the owner (whoever the conversation is with); without it, the
// message goes to the session's own. The owner keeps the choice of the thread (take one, begin one, close it) and draws its head in the slot `head` (who is spoken to,
// the session read, `retitle`, `busy`, `failure`); `retitled` tells it to read its own list again, `draft` whether a message is being written. The default slot is what the owner puts above the thread (its bar, its
// context); `footer` is what it puts above the field (a note about what is written), in the thread and while nothing is read; `empty` is what is drawn while nothing is read (`reading`: a session is, but its read has not answered). `composer` is the field's words: its `surface`, its
// `dataTest` (the start has `<dataTest>-start`, and `message-start` without a composer), its `label` and `placeholder`, whether it offers files, and `prefill`, the text an empty draft starts with (never over what is written). Without a `composer` the field is the session's own (`SessionComposer`: its message, its help says whether a run goes). The draft is kept for the life of the tab, not the region's (a panel closed keeps it).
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
const emit = defineEmits<{ retitled: []; draft: [writing: boolean] }>();
const now = useNow();
const thread = ref<{ follow: () => void } | null>(null);
defineExpose({ follow: () => thread.value?.follow() });
const { data, chat, persona, live, text, files, sending, annotating, submit, retitle, refresh } = useSessionTalk(() => props.session, { send: () => props.send, files: () => !props.composer || !!props.composer.files, retitled: () => emit("retitled"), owner: () => props.owner });
watch(() => props.composer?.prefill, (v) => { if (v && !text.value) text.value = v; }, { immediate: true });
watch(() => props.moved, (now, before) => { if (now !== before) void refresh(); });   // the owner knows the session moved (a message told, an ask answered)
watch(text, (v) => emit("draft", !!v.trim()), { immediate: true });
onBeforeUnmount(() => emit("draft", false));   // the owner's tab says « message en cours » while one is written
// The thread draws a field of its own where the start drew one: a field that had the focus when the read answered gives it to its successor.
const body = ref<HTMLElement | null>(null);
watch(() => !!chat.value, async () => {
  const had = !!body.value?.contains(document.activeElement) && document.activeElement instanceof HTMLTextAreaElement;
  await nextTick();
  if (had) body.value?.querySelector("textarea")?.focus({ preventScroll: true });
}, { flush: "pre" });
const who = computed(() => chat.value?.persona ?? persona.value);
const busy = computed(() => sending.busy.value || annotating.busy.value);
</script>

<template>
  <slot name="head" :persona="who" :session="data?.session ?? null" :retitle="retitle" :busy="busy" :failure="annotating.failure.value" />
  <div ref="body" v-bind="$attrs">
    <slot />
    <SessionChat v-if="session && chat" ref="thread" :chat="chat" :session="session" :now="now">
      <template v-if="$slots.tail" #tail><slot name="tail" :last="chat.last ?? null" /></template>
      <template #footer>
        <slot name="footer" />
        <slot name="field">
          <BaseComposer v-if="composer" v-model="text" v-model:files="files" :surface="composer.surface" :about="composer.about" :busy="sending.busy.value" :failure="sending.failure.value" :label="composer.label" :placeholder="composer.placeholder" :data-test="composer.dataTest" @submit="submit" />
          <SessionComposer v-else v-model="text" :files="files ?? []" :live="live" :busy="sending.busy.value" :failure="sending.failure.value" @update:files="(v: File[]) => (files = v)" @submit="submit" />
        </slot>
      </template>
    </SessionChat>
    <div v-else class="conversation__start" :data-test="`${composer?.dataTest ?? 'message'}-start`">
      <slot name="empty" :reading="!!session" />
      <slot name="footer" />
      <slot name="field">
        <BaseComposer v-if="composer" v-model="text" v-model:files="files" :surface="composer.surface" :about="composer.about" :busy="sending.busy.value" :failure="sending.failure.value" :label="composer.label" :placeholder="composer.placeholder" :data-test="composer.dataTest" @submit="submit" />
        <SessionComposer v-else v-model="text" :files="files ?? []" :live="live" :busy="sending.busy.value" :failure="sending.failure.value" @update:files="(v: File[]) => (files = v)" @submit="submit" />
      </slot>
    </div>
  </div>
</template>
