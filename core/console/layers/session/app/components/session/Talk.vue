<script setup lang="ts">
// The Director's conversation with an agent, in a panel (ADR 0049, 0050), drawn by any page that holds a conversation: the conversations
// side by side (a new one to begin), what was said and done in it, run by run, drawn by this layer's components, what to say below (the
// first message makes it born, in the instance's repository), and its session page one click away. It names no brick: who speaks is its
// `title`, the conversations and the session are read as names and ids. Presenter: the page reads the conversation.
const props = defineProps<{
  title: string; conversations: { name: string; archived: boolean }[]; session: { id: string; name: string } | null; selected: string; fresh: boolean;
  chat: Chat | null; now: number; busy: boolean; failure: string;
}>();
const open = defineModel<boolean>("open", { required: true });
const message = defineModel<string>("message", { required: true });
const files = defineModel<File[] | undefined>("files", { default: undefined });   // unbound: the composer offers no file
const emit = defineEmits<{ tell: []; pick: [name: string]; begin: [] }>();
// The conversations drawn; « Nouvelle » is the choice of "".
const options = computed(() => [
  ...props.conversations.map((c) => ({ id: c.name, label: c.archived ? `${c.name} (archivée)` : c.name })),
  { id: "", label: "+ Nouvelle conversation" },
]);
const choose = (name: string) => (name ? emit("pick", name) : emit("begin"));
</script>

<template>
  <USlideover v-model:open="open" :title="title" :description="session ? session.name : 'pas encore commencée'"
              :ui="{ content: 'talk', body: 'talk__body' }">
    <template #actions>
      <UButton v-if="session" :to="sessionPath(session)" size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" label="Sa page" data-test="talk-page" />
    </template>
    <template #body>
      <div v-if="conversations.length" class="talk__bar" data-test="talks">
        <BaseSegmented :model-value="fresh ? '' : selected" :options="options" label="Conversations avec l'agent" data-test="talk-pick" @update:model-value="choose" />
      </div>
      <SessionChat v-if="session && chat" :chat="chat" :session="session.name" :now="now">
        <template #footer>
          <BaseComposer v-model="message" v-model:files="files" :busy="busy" :failure="failure" :rows="3" label="Dire à l'agent" placeholder="Que faut-il faire ?" data-test="talk" @submit="$emit('tell')" />
        </template>
      </SessionChat>
      <div v-else class="talk__start" data-test="talk-start">
        <BaseEmpty v-if="session">La conversation se lit…</BaseEmpty>
        <BaseEmpty v-else>Pas encore de conversation : le premier message la fait naître. L'agent agit dans le dépôt de l'instance, avec ses outils.</BaseEmpty>
        <BaseComposer v-model="message" v-model:files="files" :busy="busy" :failure="failure" :rows="3" label="Dire à l'agent" placeholder="Que faut-il faire ?" data-test="talk" @submit="$emit('tell')" />
      </div>
    </template>
  </USlideover>
</template>
