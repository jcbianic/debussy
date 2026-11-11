<script setup lang="ts">
// The Director's conversation with an agent, in a panel that opens from « Converser » in its page's header (ADR 0049): the conversations
// side by side (a new one to begin), what was said and done in it, run by run, drawn by the Session layer's components (a session is
// shown only through them), what to say below (the first message makes it born, in the instance's repository), and its session page one
// click away. Presenter: the page reads the conversation (useAgentConversation).
import type { AgentView, AssignmentView } from "../../utils/assignments";

const props = defineProps<{
  agent: AgentView; conversations: AssignmentView[]; session: AssignmentView["current"]; selected: string; fresh: boolean;
  chat: Chat | null; now: number; busy: boolean; failure: string;
}>();
const open = defineModel<boolean>("open", { required: true });
const message = defineModel<string>("message", { required: true });
const emit = defineEmits<{ tell: []; pick: [name: string]; begin: [] }>();
// The conversations drawn; « Nouvelle » is the choice of "".
const options = computed(() => [
  ...props.conversations.map((c) => ({ id: c.name, label: c.archived ? `${c.name} (archivée)` : c.name })),
  { id: "", label: "+ Nouvelle conversation" },
]);
const choose = (name: string) => (name ? emit("pick", name) : emit("begin"));
</script>

<template>
  <USlideover v-model:open="open" :title="`Conversation · ${agent.name || agent.id}`" :description="session ? session.name : 'pas encore commencée'"
              :ui="{ content: 'agent-talk', body: 'agent-talk__body' }">
    <template #actions>
      <UButton v-if="session" :to="sessionPath(session)" size="sm" color="neutral" variant="ghost" icon="i-lucide-arrow-up-right" label="Sa page" data-test="agent-talk-page" />
    </template>
    <template #body>
      <div v-if="conversations.length" class="agent-talk__bar" data-test="agent-talks">
        <BaseSegmented :model-value="fresh ? '' : selected" :options="options" label="Conversations avec l'agent" data-test="agent-talk-pick" @update:model-value="choose" />
      </div>
      <SessionChat v-if="session && chat" :chat="chat" :session="session.name" :now="now">
        <template #footer>
          <BaseComposer v-model="message" :busy="busy" :failure="failure" :rows="3" label="Dire à l'agent" placeholder="Que faut-il faire ?" data-test="agent-talk" @submit="$emit('tell')" />
        </template>
      </SessionChat>
      <div v-else class="agent-talk__start" data-test="agent-talk-start">
        <BaseEmpty v-if="session">La conversation se lit…</BaseEmpty>
        <BaseEmpty v-else>Pas encore de conversation : le premier message la fait naître. L'agent agit dans le dépôt de l'instance, avec ses outils.</BaseEmpty>
        <BaseComposer v-model="message" :busy="busy" :failure="failure" :rows="3" label="Dire à l'agent" placeholder="Que faut-il faire ?" data-test="agent-talk" @submit="$emit('tell')" />
      </div>
    </template>
  </USlideover>
</template>
