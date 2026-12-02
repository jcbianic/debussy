<script setup lang="ts">
// The region of a session's conversation (ADR 0104 D3), the one place the console reads one: given the id of the session, it reads it (`useSessionConversation`),
// draws what was said and done in it, run by run, and the field to say more, keeps the draft (one per session, and one for a session not yet born, `""`), says what is
// written and reads the session again, and renames it. What varies is `send(text, files)`, the route of the owner (the agent's, the steward's, the card's); without it, the
// message goes to the session's own. The owner keeps the choice of the thread (take one, begin one, close it) and draws its head in the slot `head` (who is spoken to,
// the session read, `retitle`, `busy`, `failure`); `retitled` tells it to read its own list again, `draft` whether a message is being written. The default slot is what the owner puts above the thread (its bar, its
// context); `empty` is what is drawn while nothing is read (`reading`: a session is, but its read has not answered). `composer` is the field's words: its `surface`, its
// `dataTest` (the start has `<dataTest>-start`), its `label` and `placeholder`, whether it offers files. Attributes fall on the body, below the head.
import type { ComposerSurface } from "~/utils/reword";

defineOptions({ inheritAttrs: false });
const props = defineProps<{
  session: string;
  send?: (text: string, files: File[]) => Promise<unknown>;
  composer: { surface: ComposerSurface; dataTest: string; about?: string; label?: string; placeholder?: string; files?: boolean };
}>();
const emit = defineEmits<{ retitled: []; draft: [writing: boolean] }>();
const api = useSessionsApi();
const now = useNow();
const { data, chat, persona, refresh } = useSessionConversation(() => props.session);
const sending = useAct();
const annotating = useAct();

const drafts = ref<Record<string, string>>({});
const attached = ref<Record<string, File[]>>({});
const text = computed({ get: () => drafts.value[props.session] ?? "", set: (v: string) => { drafts.value = { ...drafts.value, [props.session]: v }; } });
const files = computed({
  get: () => (props.composer.files ? attached.value[props.session] ?? [] : undefined),
  set: (v: File[] | undefined) => { attached.value = { ...attached.value, [props.session]: v ?? [] }; },
});

watch(text, (v) => emit("draft", !!v.trim()));   // the owner's tab says « message en cours » while one is written
const submit = () => sending.run(async () => {
  const sent = files.value ?? [];
  if (!text.value.trim() && !sent.length) return;
  if (props.send) await props.send(text.value, sent);
  else await api.tell(props.session, text.value, await Promise.all(sent.map(toUpload)));
  drafts.value = { ...drafts.value, [props.session]: "" };
  attached.value = { ...attached.value, [props.session]: [] };
  await refresh();
});
const retitle = (title: string) => annotating.run(async () => {
  await api.annotate(props.session, title);
  await refresh();
  emit("retitled");
});
const who = computed(() => chat.value?.persona ?? persona.value);
const busy = computed(() => sending.busy.value || annotating.busy.value);
</script>

<template>
  <slot name="head" :persona="who" :session="data?.session ?? null" :retitle="retitle" :busy="busy" :failure="annotating.failure.value" />
  <div v-bind="$attrs">
    <slot />
    <SessionChat v-if="session && chat" :chat="chat" :session="session" :now="now">
      <template #footer>
        <BaseComposer v-model="text" v-model:files="files" :surface="composer.surface" :about="composer.about" :busy="sending.busy.value" :failure="sending.failure.value" :label="composer.label" :placeholder="composer.placeholder" :data-test="composer.dataTest" @submit="submit" />
      </template>
    </SessionChat>
    <div v-else class="conversation__start" :data-test="`${composer.dataTest}-start`">
      <slot name="empty" :reading="!!session" />
      <BaseComposer v-model="text" v-model:files="files" :surface="composer.surface" :about="composer.about" :busy="sending.busy.value" :failure="sending.failure.value" :label="composer.label" :placeholder="composer.placeholder" :data-test="composer.dataTest" @submit="submit" />
    </div>
  </div>
</template>
