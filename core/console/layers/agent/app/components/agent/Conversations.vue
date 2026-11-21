<script setup lang="ts">
// The conversations of the Director with an agent, all of them: those held elsewhere, at the place of a brick above, and those he holds with it
// at the instance (ADR 0050, the « Converser » button's panel). Each says its place (`places`: what the brick gives each owner; « instance » for
// his own), leads to its current session and says when it waits for his answer. A presenter.
import type { AssignmentView } from "../../utils/assignments";

defineProps<{ conversations: AssignmentView[]; places: Record<string, string> }>();
const { t } = useI18n();
const tongue = useTongue();
const columns = computed<TableColumn[]>(() => [{ id: "name", label: t("agent.conversations.name") }, { id: "place", label: t("agent.conversations.place") }, { id: "session", label: t("agent.conversations.session") }]);
const rowAttrs = () => ({ "data-test": "conversation-row" });
</script>

<template>
  <BaseTable :rows="conversations" :columns="columns" :row-key="(a) => a.id" :row-attrs="rowAttrs" data-test="conversations">
    <template #cell-name="{ row }">
      <span class="assignment-name" :title="row.label || row.name">{{ row.title || row.label || row.name }}</span>
      <span v-if="row.archived" class="assignment-title">{{ t('agent.table.archived') }}</span>
    </template>
    <template #cell-place="{ row }"><span data-test="conversation-place">{{ agentPlace(row.owner, places, tongue) }}</span></template>
    <template #cell-session="{ row }">
      <span v-if="row.current" class="assignment-session">
        <SessionLink :session="row.current" />
        <SessionStatus :status="row.current.status" />
        <span v-if="row.current.awaits" class="assignment-title" data-test="conversation-awaits">{{ t('agent.conversations.awaits') }}</span>
      </span>
      <span v-else class="assignment-none">{{ t('agent.table.none') }}</span>
    </template>
  </BaseTable>
</template>
