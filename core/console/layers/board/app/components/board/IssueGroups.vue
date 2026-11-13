<script setup lang="ts">
// The board's issue groups, set in advance on this machine (kept by the ledger, never by its file): a table of them, each with its filters,
// and under it the form that adds one, or changes one its « Modifier » fills. A card is armed from their issues on the board's page.
// Presenter: the page holds the form (v-model:form) and acts.
import type { BoardGroupForm, BoardIssueGroup, BoardRepository } from "../../utils/boards";

const props = defineProps<{ groups: BoardIssueGroup[]; repositories: BoardRepository[]; busy: boolean; failure: string }>();
const several = computed(() => props.repositories.length > 1);
const form = defineModel<BoardGroupForm>("form", { required: true });
defineEmits<{ set: []; remove: [id: string] }>();
const columns = computed<TableColumn[]>(() => [
  { id: "label", label: "Groupe" }, ...(several.value ? [{ id: "repository", label: "Dépôt" }] : []), { id: "state", label: "Statuts" }, { id: "assignee", label: "Assigné" }, { id: "milestone", label: "Milestone" }, { id: "status", label: "Statut du projet" },
  { id: "actions", label: "", align: "end" },
]);
function set(field: keyof BoardGroupForm, v: string | number) { form.value = { ...form.value, [field]: String(v) }; }
</script>

<template>
  <section class="board-groups" data-test="board-groups">
    <header class="board-groups__head">
      <h2>Groupes d'issues</h2>
      <p v-if="several">Les issues du dépôt choisi pour chaque groupe d'où le board arme ses cartes · réglés sur cette machine, pas dans le fichier.</p>
      <p v-else>Les issues de <code>{{ repositories[0]?.repository || "—" }}</code> d'où le board arme ses cartes · réglés sur cette machine, pas dans le fichier.</p>
    </header>
    <BaseTable v-if="groups.length" :rows="groups" :columns="columns" :row-key="(g) => g.id" :row-attrs="(g) => ({ 'data-test': `board-group-${g.id}` })">
      <template #cell-label="{ row }"><b>{{ row.label }}</b> <code>{{ row.id }}</code></template>
      <template #cell-repository="{ row }"><span data-test="board-group-repository">{{ row.repository }}</span></template>
      <template #cell-state="{ row }">{{ boardIssueStateText(row.state) }}</template>
      <template #cell-assignee="{ row }">{{ row.assignee || "n'importe qui" }}</template>
      <template #cell-milestone="{ row }">{{ row.milestone || "n'importe lequel" }}</template>
      <template #cell-status="{ row }">{{ row.status || "n'importe lequel" }}</template>
      <template #cell-actions="{ row }">
        <span class="board-groups__actions">
          <button type="button" data-test="board-group-edit" @click="form = boardGroupForm(row)">Modifier</button>
          <button type="button" :disabled="busy" data-test="board-group-remove" @click="$emit('remove', row.id)">Retirer</button>
        </span>
      </template>
    </BaseTable>
    <p v-else class="board-none" data-test="board-groups-none">Aucun groupe : le board n'arme pas encore de carte depuis une issue.</p>
    <form class="board-groups__add" @submit.prevent="$emit('set')">
      <UInput :model-value="form.label" size="sm" placeholder="Nouveau groupe" aria-label="Libellé du groupe" data-test="board-group-label" @update:model-value="(v) => set('label', v)" />
      <UInput :model-value="form.id" size="sm" placeholder="id (un mot)" aria-label="Id du groupe" data-test="board-group-id" @update:model-value="(v) => set('id', v)" />
      <select v-if="several" :value="form.repository" class="board-move" aria-label="Dépôt" data-test="board-group-repository-choice" @change="(e) => set('repository', (e.target as HTMLSelectElement).value)">
        <option v-for="r in repositories" :key="r.id" :value="r.default ? '' : r.id">{{ r.id }}{{ r.default ? " (par défaut)" : "" }}</option>
      </select>
      <select :value="form.state" class="board-move" aria-label="Statuts" data-test="board-group-state" @change="(e) => set('state', (e.target as HTMLSelectElement).value)">
        <option v-for="s in BOARD_ISSUE_STATES" :key="s.value" :value="s.value">{{ s.label }}</option>
      </select>
      <UInput :model-value="form.assignee" size="sm" placeholder="n'importe qui" aria-label="Assigné" data-test="board-group-assignee" @update:model-value="(v) => set('assignee', v)" />
      <UInput :model-value="form.milestone" size="sm" placeholder="n'importe lequel" aria-label="Milestone" data-test="board-group-milestone" @update:model-value="(v) => set('milestone', v)" />
      <UInput :model-value="form.status" size="sm" placeholder="statut : Todo, In progress…" aria-label="Statut sur le projet" data-test="board-group-status" @update:model-value="(v) => set('status', v)" />
      <UButton type="submit" size="sm" label="Poser" :loading="busy" :disabled="!form.id.trim()" data-test="board-group-set" />
    </form>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-group-error">{{ failure }}</BaseNotice>
  </section>
</template>
