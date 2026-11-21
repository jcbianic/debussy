<script setup lang="ts">
// The Director's conversation with an agent, in a panel (ADR 0049, 0050), drawn by any page that holds a conversation: the conversations
// side by side (a new one to begin), what was said and done in it, run by run, drawn by this layer's components, what to say below (the
// first message makes it born, in the instance's repository), and its session page one click away. It names no brick: who speaks is its
// `title`, the conversations and the session are read as names and ids. Presenter: the page reads the conversation.
// Its words are the conversation with an agent's by default; a panel that speaks to someone else says so (`speech`, `placeholder`,
// `start`, `fresh`, `bar`: the discussion about an agent, with the instance's steward); it may say a line of context (`context`: the rights of
// the one spoken to), above the conversations.
const props = withDefaults(defineProps<{
  title: string; conversations: { name: string; archived: boolean }[]; session: { id: string; name: string } | null; selected: string; fresh: boolean;
  chat: Chat | null; now: number; busy: boolean; failure: string;
  context?: string; speech?: string; placeholder?: string; start?: string; freshLabel?: string; bar?: string;
}>(), { context: "", speech: undefined, placeholder: undefined, start: undefined, freshLabel: undefined, bar: undefined });
const { t } = useI18n();   // what a page does not say, the panel says in the reader's language
const speechText = computed(() => props.speech ?? t("session.talk.speech"));
const placeholderText = computed(() => props.placeholder ?? t("session.talk.placeholder"));
const startText = computed(() => props.start ?? t("session.talk.start"));
const barText = computed(() => props.bar ?? t("session.talk.bar"));
const open = defineModel<boolean>("open", { required: true });
const message = defineModel<string>("message", { required: true });
const files = defineModel<File[] | undefined>("files", { default: undefined });   // unbound: the composer offers no file
const emit = defineEmits<{ tell: []; pick: [name: string]; begin: [] }>();
// The conversations drawn; « Nouvelle » is the choice of "".
const options = computed(() => [
  ...props.conversations.map((c) => ({ id: c.name, label: c.archived ? t("session.talk.archived", { name: c.name }) : c.name })),
  { id: "", label: props.freshLabel ?? t("session.talk.fresh") },
]);
const choose = (name: string) => (name ? emit("pick", name) : emit("begin"));
</script>

<template>
  <USlideover v-model:open="open" :title="title" :description="session ? session.name : t('session.talk.notStarted')"
              :ui="{ content: 'talk', body: 'talk__body' }">
    <template #actions>
      <UButton v-if="session" :to="sessionPath(session)" size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" :label="t('session.talk.page')" data-test="talk-page" />
    </template>
    <template #body>
      <p v-if="context" class="talk__context" data-test="talk-context">{{ context }}</p>
      <div v-if="conversations.length" class="talk__bar" data-test="talks">
        <BaseSegmented :model-value="fresh ? '' : selected" :options="options" :label="barText" data-test="talk-pick" @update:model-value="choose" />
      </div>
      <SessionChat v-if="session && chat" :chat="chat" :session="session.name" :now="now">
        <template #footer>
          <BaseComposer v-model="message" v-model:files="files" surface="agent-talk" :busy="busy" :failure="failure" :label="speechText" :placeholder="placeholderText" data-test="talk" @submit="$emit('tell')" />
        </template>
      </SessionChat>
      <div v-else class="talk__start" data-test="talk-start">
        <BaseEmpty v-if="session">{{ t('session.talk.reading') }}</BaseEmpty>
        <BaseEmpty v-else>{{ startText }}</BaseEmpty>
        <BaseComposer v-model="message" v-model:files="files" surface="agent-talk" :busy="busy" :failure="failure" :label="speechText" :placeholder="placeholderText" data-test="talk" @submit="$emit('tell')" />
      </div>
    </template>
  </USlideover>
</template>
