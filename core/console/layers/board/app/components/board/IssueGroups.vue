<script setup lang="ts">
// The board's groups, of issues or of pull requests, set in advance on this machine (kept by the ledger, never by its file): a table of
// them, each with its filters, and under it the form that adds one (Issues | PR), or changes one its « Modifier » fills. A card is armed
// from the issues or the pull requests of a group on the board's page.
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
  { id: "label", label: t("board.groups.col.group") }, { id: "kind", label: t("board.groups.col.kind") }, ...(several.value ? [{ id: "repository", label: t("board.groups.col.repository") }] : []), { id: "labels", label: t("board.groups.col.labels") },
  { id: "state", label: t("board.groups.col.state") }, { id: "assignee", label: t("board.groups.col.assignee") }, { id: "milestone", label: t("board.groups.col.milestone") },
  { id: "actions", label: "", align: "end" },
]);
const pulls = computed(() => form.value.kind === "pulls");
const kinds = computed(() => [{ id: "issues", label: t("board.groups.option.issues") }, { id: "pulls", label: t("board.groups.option.pulls") }]);
/** Changing the kind starts the form over for it (a pull group is assigned to no one), keeping what names the group and where it reads. */
const kind = computed({ get: () => form.value.kind, set: (k: string) => { const { id, label, repository } = form.value; form.value = { ...emptyBoardGroup(k), id, label, repository }; } });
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
      <template #cell-kind="{ row }"><span class="kind" data-test="board-group-kind-cell">{{ row.kind === "pulls" ? t('board.groups.kind.pulls') : t('board.groups.kind.issues') }}</span></template>
      <template #cell-labels="{ row }"><template v-if="row.labels.length"><template v-for="l in row.labels" :key="l"><span class="lbl">{{ l }}</span>{{ " " }}</template></template><span v-else class="na">{{ t('board.groups.noLabels') }}</span></template>
      <template #cell-repository="{ row }"><span data-test="board-group-repository">{{ row.repository }}</span></template>
      <template #cell-state="{ row }">{{ row.kind === "pulls" ? t('board.issue.states.open') : boardIssueStateText(row.state, tongue) }}</template>
      <template #cell-assignee="{ row }">{{ row.assignee || t('board.groups.anyone') }}</template>
      <template #cell-milestone="{ row }"><span v-if="row.kind === 'pulls'" class="na">—</span><template v-else>{{ row.milestone || t('board.groups.all') }} · {{ row.status || t('board.groups.all') }}</template></template>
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
      <BaseSegmented v-model="kind" :options="kinds" :label="t('board.groups.kindLabel')" data-test="board-group-kind" />
      <UInput :model-value="form.label" size="sm" :placeholder="t('board.groups.newGroup')" :aria-label="t('board.groups.groupLabel')" data-test="board-group-label" @update:model-value="(v) => set('label', v)" />
      <UInput :model-value="form.id" size="sm" :placeholder="t('board.groups.idPlaceholder')" :aria-label="t('board.groups.groupId')" data-test="board-group-id" @update:model-value="(v) => set('id', v)" />
      <select v-if="several" :value="form.repository" class="board-move" :aria-label="t('board.groups.repositoryLabel')" data-test="board-group-repository-choice" @change="(e) => set('repository', (e.target as HTMLSelectElement).value)">
        <option v-for="r in repositories" :key="r.id" :value="r.default ? '' : r.id">{{ r.id }}{{ r.default ? t('board.repositoryFacts.default') : "" }}</option>
      </select>
      <UInput v-if="pulls" :model-value="form.labels" size="sm" :placeholder="t('board.groups.labelsPlaceholder')" :aria-label="t('board.groups.labelsLabel')" data-test="board-group-labels" @update:model-value="(v) => set('labels', v)" />
      <select v-if="!pulls" :value="form.state" class="board-move" :aria-label="t('board.groups.statesLabel')" data-test="board-group-state" @change="(e) => set('state', (e.target as HTMLSelectElement).value)">
        <option v-for="s in BOARD_ISSUE_STATES" :key="s.value" :value="s.value">{{ label(s.label) }}</option>
      </select>
      <UInput :model-value="form.assignee" size="sm" :placeholder="t('board.groups.anyone')" :aria-label="t('board.groups.assigneeLabel')" data-test="board-group-assignee" @update:model-value="(v) => set('assignee', v)" />
      <UInput v-if="!pulls" :model-value="form.milestone" size="sm" :placeholder="t('board.groups.any')" :aria-label="t('board.groups.milestoneLabel')" data-test="board-group-milestone" @update:model-value="(v) => set('milestone', v)" />
      <UInput v-if="!pulls" :model-value="form.status" size="sm" :placeholder="t('board.groups.statusPlaceholder')" :aria-label="t('board.groups.statusLabel')" data-test="board-group-status" @update:model-value="(v) => set('status', v)" />
      <UButton type="submit" size="sm" :label="t('board.groups.set')" :loading="busy" :disabled="!form.id.trim() || (pulls && !form.labels.trim())" data-test="board-group-set" />
    </form>
    <p class="board-groups__note" data-test="board-group-note">{{ pulls ? t('board.groups.notePulls') : t('board.groups.noteIssues') }}</p>
    </details>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-group-error">{{ failure }}</BaseNotice>
  </section>
</template>
