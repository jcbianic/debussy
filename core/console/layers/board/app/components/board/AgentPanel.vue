<script setup lang="ts">
// A recruit's panel on a board's page (card 171): a drawer with two tabs, « En cours » (`BoardAgentWork`: what the agent does on the board, the one a click on an agent
// opens, unless a conversation waits for the Director) and « Conversation » (`SessionTalkPane`, the conversation with it as the agent's page draws it, with the same
// props and models). `tab` is the page's; the panel says which the Director chooses. The drawer's own `title` is its accessible name. Presenter: the page reads.
import type { Persona } from "~/utils/persona";
import type { BoardAgentWork as WorkRead, BoardPresence, BoardRecruit } from "../../utils/boardTeam";

defineProps<{
  recruit: BoardRecruit | undefined; presence?: BoardPresence; work: WorkRead | null; board: string; cardTo: (card: { board: string; id: number }) => string; sessionTo: (session: string) => string;
  title: string; conversations: { name: string; title: string; current?: { title: string } | null; cost_usd: number; archived: boolean; outcome: string; working: boolean; due: boolean }[]; session: { id: string; name: string } | null; selected: string; fresh: boolean;
  chat: Chat | null; now: number; busy: boolean; failure: string; persona: Persona | null; agentTo: string; retitleFailure: string;
  context?: string; speech?: string; start?: string;
}>();
const open = defineModel<boolean>("open", { required: true });
const tab = defineModel<"work" | "talk">("tab", { required: true });
const message = defineModel<string>("message", { required: true });
const files = defineModel<File[] | undefined>("files", { default: undefined });
defineEmits<{ tell: []; pick: [name: string]; begin: []; retitle: [title: string] }>();
const { t } = useI18n();
const tabs = computed(() => [{ id: "work" as const, label: t("board.agentPanel.work") }, { id: "talk" as const, label: t("board.agentPanel.talk") }]);
</script>

<template>
  <USlideover v-model:open="open" :title="title" :ui="{ content: 'talk' }">
    <template #content="{ close }">
      <div class="agent-panel__tabs">
        <BaseSegmented v-model="tab" :options="tabs" :label="t('board.agentPanel.label')" data-test="agent-tabs" />
        <UButton color="neutral" variant="ghost" size="sm" icon="i-lucide-x" :aria-label="t('board.agentPanel.close')" data-test="agent-close" @click="close" />
      </div>
      <BoardAgentWork v-if="tab === 'work' && recruit" :recruit="recruit" :presence="presence" :work="work" :board="board" :now="now" :card-to="cardTo" :session-to="sessionTo" @talk="tab = 'talk'" />
      <SessionTalkPane v-else-if="tab === 'talk'" v-model:message="message" v-model:files="files" :title="title" :conversations="conversations" :session="session" :selected="selected" :fresh="fresh" :chat="chat" :now="now" :busy="busy" :failure="failure" :persona="persona" :agent-to="agentTo" :retitle-failure="retitleFailure" :context="context" :speech="speech" :start="start" @tell="$emit('tell')" @pick="$emit('pick', $event)" @begin="$emit('begin')" @retitle="$emit('retitle', $event)" @dismiss="close" />
    </template>
  </USlideover>
</template>
