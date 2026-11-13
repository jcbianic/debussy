<script setup lang="ts">
// Arm a card from an issue, one at a time, in a dialog of two panes. On the left, the board's issue groups (to choose when there are
// several) and their filters in words, as the brick computed them, a search and a filter on the status the issues have on their GitHub
// Project (the group's own at first, another chosen here), then the group's issues, read on GitHub by the page when the dialog
// opens (and on « Relire »); an issue already armed shows its card and cannot be chosen. On the right, the issue chosen, seen before it is
// armed: what it says, its text, its link, and the one button that arms it. Presenter: the page holds the form (v-model:form), reads and
// sends (useBoard).
import type { BoardArmable, BoardArming, BoardIssueGroup } from "../../utils/boards";

const props = defineProps<{ board: string; groups: BoardIssueGroup[]; armable: BoardArmable | null; reading: boolean; readFailure: string; busy: boolean; error: string }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<BoardArming>("form", { required: true });
defineEmits<{ submit: []; read: [] }>();
const group = computed(() => boardArmingGroup(props.groups, form.value));
const chosen = computed(() => boardChosenIssue(props.armable, form.value));
const status = computed(() => boardArmingStatus(props.groups, form.value));
const shown = computed(() => (props.armable ? boardArmableIssues(props.armable, form.value, status.value) : []));
const statuses = computed(() => (props.armable ? props.armable.statuses : []));
function setForm(change: Partial<BoardArming>) { form.value = { ...form.value, ...change }; }
const tabs = computed(() => props.groups.map((g) => ({ id: g.id, label: g.connected ? `${g.label} · ${g.repository}` : g.label })));
/** Another group: the issue chosen in the one before is dropped. */
const tab = computed({ get: () => group.value?.id ?? "", set: (g: string) => { form.value = { ...form.value, group: g, issue: 0, status: null }; } });
function choose(issue: number) { form.value = { ...form.value, issue }; }
</script>

<template>
  <UModal v-model:open="open" title="Armer une carte depuis une issue" :ui="{ content: 'board-arm-dialog' }">
    <UButton icon="i-lucide-git-pull-request-arrow" label="Armer depuis une issue" color="neutral" variant="outline" data-test="board-arm" />
    <template #body>
      <form class="board-arm" @submit.prevent="$emit('submit')">
        <div class="board-arm__list">
          <BaseSegmented v-if="groups.length > 1" v-model="tab" :options="tabs" label="Groupe d'issues" data-test="board-arm-group" />
          <div class="board-arm__head">
            <p class="board-arm__criteria" data-test="board-arm-criteria">
              <b v-if="groups.length === 1">{{ group?.label }} : </b>{{ group?.criteria }}<span v-if="armable"> — {{ armable.repository }}</span>
            </p>
            <UButton icon="i-lucide-refresh-cw" label="Relire" color="neutral" variant="ghost" size="xs" :loading="reading" data-test="board-arm-read" @click="$emit('read')" />
          </div>
          <div class="board-arm__filters">
            <BaseSearch :model-value="form.query" label="Chercher une issue" placeholder="Chercher (numéro, titre, texte, étiquette)" data-test="board-arm-search" @update:model-value="(q: string) => setForm({ query: q })" />
            <select v-if="statuses.length" :value="status" class="board-move" aria-label="Statut sur le projet" data-test="board-arm-status" @change="(e) => setForm({ status: (e.target as HTMLSelectElement).value })">
              <option value="">Tous les statuts</option>
              <option v-for="s in statuses" :key="s" :value="s">{{ s }}</option>
            </select>
          </div>
          <UAlert v-if="readFailure" color="error" variant="subtle" :title="readFailure" data-test="board-arm-read-failure" />
          <p v-else-if="!armable" class="board-arm__empty">Lecture des issues sur GitHub…</p>
          <p v-else-if="!armable.issues.length" class="board-arm__empty" data-test="board-arm-none">Aucune issue ne répond à ces filtres.</p>
          <p v-else-if="!shown.length" class="board-arm__empty" data-test="board-arm-nomatch">Aucune issue ne répond à cette recherche{{ status ? ` avec le statut « ${status} »` : "" }}.</p>
          <ul v-else class="board-arm__issues" data-test="board-arm-issues">
            <li v-for="x in shown" :key="x.issue.number" :data-armed="x.card ? true : undefined" :data-chosen="form.issue === x.issue.number || undefined">
              <button type="button" class="board-arm__issue" :disabled="!!x.card" :aria-pressed="form.issue === x.issue.number" data-test="board-arm-issue" @click="choose(x.issue.number)">
                <span class="num">#{{ x.issue.number }}</span><span class="board-arm__title">{{ x.issue.title }}</span>
                <BasePill v-if="boardIssueStatus(x.issue)" outline data-test="board-arm-issue-status">{{ boardIssueStatus(x.issue) }}</BasePill>
              </button>
              <NuxtLink v-if="x.card" :to="boardCardPath(board, x.card)" class="board-arm__card" data-test="board-arm-card">carte {{ x.card }}</NuxtLink>
            </li>
          </ul>
        </div>
        <aside class="board-arm__preview" data-test="board-arm-preview">
          <template v-if="chosen">
            <h3><span class="num">#{{ chosen.number }}</span> {{ chosen.title }}</h3>
            <p class="board-arm__facts">{{ boardIssueFacts(chosen) || "ni étiquette, ni assigné, ni milestone" }}</p>
            <p v-if="boardIssueStatus(chosen)" class="board-arm__facts" data-test="board-arm-chosen-status">Statut : {{ boardIssueStatus(chosen) }}</p>
            <div class="board-arm__body" data-test="board-arm-body">{{ chosen.body || "(pas de texte : le titre dit ce qui est demandé)" }}</div>
            <a v-if="chosen.url" :href="chosen.url" target="_blank" rel="noopener" class="board-arm__link">voir sur GitHub</a>
            <UAlert v-if="error" color="error" variant="subtle" :title="error" data-test="board-arm-error" />
            <UButton type="submit" icon="i-lucide-git-pull-request-arrow" :label="`Armer #${chosen.number}`" :loading="busy" block data-test="board-arm-submit" />
          </template>
          <p v-else class="board-arm__empty board-arm__hint">Choisissez une issue : elle deviendra une carte du board, une à la fois.</p>
        </aside>
      </form>
    </template>
  </UModal>
</template>
