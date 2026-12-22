<script setup lang="ts">
import type { AssignmentView } from "../../utils/assignments";

defineProps<{ discussions: AssignmentView[] }>();
defineEmits<{ open: [name: string] }>();
const { t } = useI18n();
const columns = computed<TableColumn[]>(() => [{ id: "name", label: t("agent.discussions.name") }, { id: "session", label: t("agent.conversations.session") }]);
const rowAttrs = () => ({ "data-test": "discussion-row" });
</script>

<template>
  <BaseTable :rows="discussions" :columns="columns" :row-key="(a) => a.id" :row-attrs="rowAttrs" data-test="discussions">
    <template #cell-name="{ row }">
      <button type="button" class="agent-skill-name" :title="row.title || row.label || row.name" data-test="discussion-open" @click="$emit('open', row.name)">{{ row.name }}</button>
      <span v-if="row.archived" class="assignment-title">{{ t('agent.table.archived') }}</span>
    </template>
    <template #cell-session="{ row }">
      <span v-if="row.current" class="assignment-session">
        <SessionLink :session="row.current" />
        <SessionStatus :status="row.current.status" />
        <span v-if="row.hand.who === 'director'" class="assignment-title" data-test="discussion-awaits">{{ t('agent.conversations.awaits') }}</span>
      </span>
      <span v-else class="assignment-none">{{ t('agent.table.none') }}</span>
    </template>
  </BaseTable>
</template>
