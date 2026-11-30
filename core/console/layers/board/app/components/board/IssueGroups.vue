<script setup lang="ts">
// The board's issue groups, set in advance on this machine (kept by the ledger, never by its file): a table of them, each with its filters,
// and under it the form that adds one, or changes one its « Modifier » fills. A card is armed from their issues on the board's page.
// Presenter: the page holds the form (v-model:form) and acts.
import type { BoardGroupForm, BoardIssueGroup, BoardRepository } from "../../utils/boardArming";

const props = defineProps<{ groups: BoardIssueGroup[]; repositories: BoardRepository[]; busy: boolean; failure: string }>();
const { t } = useI18n();
const label = useLabel();
const tongue = useTongue();
const several = computed(() => props.repositories.length > 1);
const form = defineModel<BoardGroupForm>("form", { required: true });
defineEmits<{ set: []; remove: [id: string] }>();
const columns = computed<TableColumn[]>(() => [
  { id: "label", label: t("board.groups.col.group") }, ...(several.value ? [{ id: "repository", label: t("board.groups.col.repository") }] : []), { id: "state", label: t("board.groups.col.state") }, { id: "assignee", label: t("board.groups.col.assignee") }, { id: "milestone", label: t("board.groups.col.milestone") }, { id: "status", label: t("board.groups.col.status") },
  { id: "actions", label: "", align: "end" },
]);
const adding = ref(false);   // the form to add or to change a group is folded until asked for
function set(field: keyof BoardGroupForm, v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
</script>

<template>
  <section class="board-groups" data-test="board-groups">
    <header class="board-groups__head">
      <h2>{{ t('board.groups.title') }}</h2>
      <p v-if="several">{{ t('board.groups.hintSeveral') }}</p>
      <i18n-t v-else keypath="board.groups.hintOne" tag="p"><template #repository><code>{{ repositories[0]?.repository || "—" }}</code></template></i18n-t>
    </header>
    <BaseTable v-if="groups.length" :rows="groups" :columns="columns" :row-key="(g) => g.id" :row-attrs="(g) => ({ 'data-test': `board-group-${g.id}` })">
      <template #cell-label="{ row }"><b>{{ row.label }}</b> <code>{{ row.id }}</code></template>
      <template #cell-repository="{ row }"><span data-test="board-group-repository">{{ row.repository }}</span></template>
      <template #cell-state="{ row }">{{ boardIssueStateText(row.state, tongue) }}</template>
      <template #cell-assignee="{ row }">{{ row.assignee || t('board.groups.anyone') }}</template>
      <template #cell-milestone="{ row }">{{ row.milestone || t('board.groups.any') }}</template>
      <template #cell-status="{ row }">{{ row.status || t('board.groups.any') }}</template>
      <template #cell-actions="{ row }">
        <span class="board-groups__actions">
          <button type="button" data-test="board-group-edit" @click="form = boardGroupForm(row); adding = true">{{ t('board.groups.edit') }}</button>
          <button type="button" :disabled="busy" data-test="board-group-remove" @click="$emit('remove', row.id)">{{ t('board.groups.remove') }}</button>
        </span>
      </template>
    </BaseTable>
    <p v-else class="board-none" data-test="board-groups-none">{{ t('board.groups.none') }}</p>
    <details class="board-groups__fold" data-test="board-group-add-fold" :open="adding" @toggle="adding = ($event.target as HTMLDetailsElement).open">
    <summary>{{ t('board.groups.add') }}</summary>
    <form class="board-groups__add" @submit.prevent="$emit('set')">
      <UInput :model-value="form.label" size="sm" :placeholder="t('board.groups.newGroup')" :aria-label="t('board.groups.groupLabel')" data-test="board-group-label" @update:model-value="(v) => set('label', v)" />
      <UInput :model-value="form.id" size="sm" :placeholder="t('board.groups.idPlaceholder')" :aria-label="t('board.groups.groupId')" data-test="board-group-id" @update:model-value="(v) => set('id', v)" />
      <select v-if="several" :value="form.repository" class="board-move" :aria-label="t('board.groups.repositoryLabel')" data-test="board-group-repository-choice" @change="(e) => set('repository', (e.target as HTMLSelectElement).value)">
        <option v-for="r in repositories" :key="r.id" :value="r.default ? '' : r.id">{{ r.id }}{{ r.default ? t('board.repositoryFacts.default') : "" }}</option>
      </select>
      <select :value="form.state" class="board-move" :aria-label="t('board.groups.statesLabel')" data-test="board-group-state" @change="(e) => set('state', (e.target as HTMLSelectElement).value)">
        <option v-for="s in BOARD_ISSUE_STATES" :key="s.value" :value="s.value">{{ label(s.label) }}</option>
      </select>
      <UInput :model-value="form.assignee" size="sm" :placeholder="t('board.groups.anyone')" :aria-label="t('board.groups.assigneeLabel')" data-test="board-group-assignee" @update:model-value="(v) => set('assignee', v)" />
      <UInput :model-value="form.milestone" size="sm" :placeholder="t('board.groups.any')" :aria-label="t('board.groups.milestoneLabel')" data-test="board-group-milestone" @update:model-value="(v) => set('milestone', v)" />
      <UInput :model-value="form.status" size="sm" :placeholder="t('board.groups.statusPlaceholder')" :aria-label="t('board.groups.statusLabel')" data-test="board-group-status" @update:model-value="(v) => set('status', v)" />
      <UButton type="submit" size="sm" :label="t('board.groups.set')" :loading="busy" :disabled="!form.id.trim()" data-test="board-group-set" />
    </form>
    </details>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-group-error">{{ failure }}</BaseNotice>
  </section>
</template>
