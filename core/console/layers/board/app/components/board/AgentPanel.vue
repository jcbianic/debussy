<script setup lang="ts">
import type { Persona } from "~/utils/persona";
import type { BoardAgentWork as WorkRead, BoardPresence, BoardRecruit } from "../../utils/boardTeam";

defineProps<{
  recruit: BoardRecruit | undefined; presence?: BoardPresence; work: WorkRead | null; board: string; cardTo: (card: { board: string; id: number }) => string; sessionTo: (session: string) => string;
  title: string; conversations: { name: string; title: string; current?: { title: string } | null; cost_usd: number; archived: boolean; outcome: string; working: boolean; due: boolean }[]; session: { id: string; name: string } | null; selected: string; fresh: boolean;
  clock: () => number; persona: Persona | null; agentTo: string; send?: (text: string, files: File[]) => Promise<unknown>;
  context?: string; speech?: string; start?: string;
}>();
const open = defineModel<boolean>("open", { required: true });
const tab = defineModel<"work" | "talk">("tab", { required: true });
defineEmits<{ pick: [name: string]; begin: []; retitled: [] }>();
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
      <BoardAgentWork v-if="tab === 'work' && recruit" :recruit="recruit" :presence="presence" :work="work" :board="board" :now="clock()" :card-to="cardTo" :session-to="sessionTo" @talk="tab = 'talk'" />
      <SessionTalkPane v-else-if="tab === 'talk'" :title="title" :conversations="conversations" :session="session" :selected="selected" :fresh="fresh" :persona="persona" :agent-to="agentTo" :send="send" :files="false" :context="context" :speech="speech" :start="start" @pick="$emit('pick', $event)" @begin="$emit('begin')" @retitled="$emit('retitled')" @dismiss="close" />
    </template>
  </USlideover>
</template>
