<script setup lang="ts">
// Arm a card from an issue, or from a pull request (card 442: the `pull` slot, the region of that tab), one at a time, in a dialog of two panes. On the left, the board's issue groups (to choose when there are
// several) and their filters in words, as the brick computed them, a search and a filter on the status the issues have on their GitHub
// Project (the group's own at first, another chosen here), then the group's issues, read by the page when the dialog
// opens (from a minute of memory; anew on « Relire »); an issue already armed shows its card and cannot be chosen. On the right, the issue chosen, seen before it is
// armed: what it says, its text, its link, and the one button that arms it. Presenter: the page holds the form (v-model:form), reads and
// sends (useBoard).
import type { BoardArmable, BoardArming, BoardIssueGroup } from "../../utils/boardArming";

const props = defineProps<{ board: string; pull: boolean; groups: BoardIssueGroup[]; armable: BoardArmable | null; reading: boolean; readFailure: string; busy: boolean; error: string }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<BoardArming>("form", { required: true });
defineEmits<{ submit: []; read: [] }>();
const group = computed(() => boardArmingGroup(props.groups, form.value));
const chosen = computed(() => boardChosenIssue(props.armable, form.value));
const status = computed(() => boardArmingStatus(props.groups, form.value));
const shown = computed(() => (props.armable ? boardArmableIssues(props.armable, form.value, status.value) : []));
const statuses = computed(() => (props.armable ? props.armable.statuses : []));
function setForm(change: Partial<BoardArming>) { form.value = { ...form.value, ...change }; }
const groupTabs = computed(() => props.groups.map((g) => ({ id: g.id, label: g.connected ? `${g.label} · ${g.repository}` : g.label })));
/** Another group: the issue chosen in the one before is dropped. */
const groupTab = computed({ get: () => group.value?.id ?? "", set: (g: string) => { form.value = { ...form.value, group: g, issue: 0, status: null }; } });
const { t } = useI18n();
const tongue = useTongue();
/** The tab: the one chosen, else the issues' when the board has issue groups, else the pull requests'. Both are offered only when both can be used. */
const chosenTab = ref<"issue" | "pull" | null>(null);
const shownTab = computed(() => chosenTab.value ?? (props.groups.length || !props.pull ? "issue" : "pull"));
const armTabs = computed(() => [{ id: "issue", label: t("board.arm.tabIssue") }, { id: "pull", label: t("board.arm.tabPull") }]);
function choose(issue: number) { form.value = { ...form.value, issue }; }
</script>

<template>
  <UModal v-model:open="open" :title="t('board.arm.title')" :ui="{ content: 'board-arm-dialog' }">
    <UButton icon="i-lucide-git-pull-request-arrow" :label="t('board.arm.trigger')" color="neutral" variant="outline" data-test="board-arm" />
    <template #body>
      <BaseSegmented v-if="pull && groups.length" :model-value="shownTab" :options="armTabs" :label="t('board.arm.tabsLabel')" data-test="board-arm-tab" @update:model-value="(v: string) => (chosenTab = v as 'issue' | 'pull')" />
      <slot v-if="shownTab === 'pull'" name="pull" />
      <form v-else class="board-arm" @submit.prevent="$emit('submit')">
        <div class="board-arm__list">
          <BaseSegmented v-if="groups.length > 1" v-model="groupTab" :options="groupTabs" :label="t('board.arm.groupLabel')" data-test="board-arm-group" />
          <div class="board-arm__head">
            <p class="board-arm__criteria" data-test="board-arm-criteria">
              <b v-if="groups.length === 1">{{ group?.label }} : </b>{{ group?.criteria }}<span v-if="armable"> — {{ armable.repository }}</span>
            </p>
            <UButton icon="i-lucide-refresh-cw" :label="t('board.arm.reread')" color="neutral" variant="ghost" size="xs" :loading="reading" data-test="board-arm-read" @click="$emit('read')" />
          </div>
          <div class="board-arm__filters">
            <BaseSearch :model-value="form.query" :label="t('board.arm.searchLabel')" :placeholder="t('board.arm.searchPlaceholder')" data-test="board-arm-search" @update:model-value="(q: string) => setForm({ query: q })" />
            <select v-if="statuses.length" :value="status" class="board-move" :aria-label="t('board.arm.statusLabel')" data-test="board-arm-status" @change="(e) => setForm({ status: (e.target as HTMLSelectElement).value })">
              <option value="">{{ t('board.arm.allStatuses') }}</option>
              <option v-for="s in statuses" :key="s" :value="s">{{ s }}</option>
            </select>
          </div>
          <UAlert v-if="readFailure" color="error" variant="subtle" :title="readFailure" data-test="board-arm-read-failure" />
          <p v-else-if="!armable" class="board-arm__empty">{{ t('board.arm.reading') }}</p>
          <p v-else-if="!armable.issues.length" class="board-arm__empty" data-test="board-arm-none">{{ t('board.arm.none') }}</p>
          <p v-else-if="!shown.length" class="board-arm__empty" data-test="board-arm-nomatch">{{ status ? t('board.arm.noMatchStatus', { status }) : t('board.arm.noMatch') }}</p>
          <ul v-else class="board-arm__issues" data-test="board-arm-issues">
            <li v-for="x in shown" :key="x.issue.number" :data-armed="x.card ? true : undefined" :data-chosen="form.issue === x.issue.number || undefined">
              <button type="button" class="board-arm__issue" :disabled="!!x.card" :aria-pressed="form.issue === x.issue.number" data-test="board-arm-issue" @click="choose(x.issue.number)">
                <span class="num">#{{ x.issue.number }}</span><span class="board-arm__title">{{ x.issue.title }}</span>
                <BasePill v-if="boardIssueStatus(x.issue)" outline data-test="board-arm-issue-status">{{ boardIssueStatus(x.issue) }}</BasePill>
              </button>
              <NuxtLink v-if="x.card" :to="cardPath({ id: x.card })" class="board-arm__card" data-test="board-arm-card">{{ t('board.arm.card', { id: x.card }) }}</NuxtLink>
            </li>
          </ul>
        </div>
        <aside class="board-arm__preview" data-test="board-arm-preview">
          <template v-if="chosen">
            <h3><span class="num">#{{ chosen.number }}</span> {{ chosen.title }}</h3>
            <p class="board-arm__facts">{{ boardIssueFacts(chosen, tongue) || t('board.arm.noFacts') }}</p>
            <p v-if="boardIssueStatus(chosen)" class="board-arm__facts" data-test="board-arm-chosen-status">{{ t('board.arm.statusIs', { status: boardIssueStatus(chosen) }) }}</p>
            <div class="board-arm__body" data-test="board-arm-body">{{ chosen.body || t('board.arm.noText') }}</div>
            <a v-if="chosen.url" :href="chosen.url" target="_blank" rel="noopener" class="board-arm__link">{{ t('board.arm.seeOnGithub') }}</a>
            <UAlert v-if="error" color="error" variant="subtle" :title="error" data-test="board-arm-error" />
            <UButton type="submit" icon="i-lucide-git-pull-request-arrow" :label="t('board.arm.submit', { n: chosen.number })" :loading="busy" block data-test="board-arm-submit" />
          </template>
          <p v-else class="board-arm__empty board-arm__hint">{{ t('board.arm.hint') }}</p>
        </aside>
      </form>
    </template>
  </UModal>
</template>
