<script setup lang="ts">
// The spent group of a clone (card 554, *à nettoyer*): the worktrees of finished cards. Its count, two bullets (what may go, what was closed
// without delivery) and the list on demand: branch, card, path, and why it stays when it does. Presenter: the brick chose the branches and said
// why one stays (`stays`); nothing is computed here but the cut of the list.
import { SPENT_LIST_LIMIT, type CloneBranch } from "../../utils/cardClone.ts";
import { shortPath } from "../../../../../app/utils/format.ts";
import type { Schemas } from "~/utils/gateway.gen";
import { spentSummary } from "../../composables/useCardCloneSpent.ts";

const props = defineProps<{ branches: readonly CloneBranch[]; total: number; all?: readonly CloneBranch[]; clean?: number; can?: boolean; busy?: boolean; report?: Schemas["CloneTidied"]; failed?: string }>();
const emit = defineEmits<{ ask: []; dismiss: []; copy: [path: string] }>();
const { t } = useI18n();
const open = ref(false);
const group = computed(() => props.all ?? props.branches);
const removable = computed(() => group.value.filter((b) => !b.stays).length);
const undelivered = computed(() => group.value.filter((b) => b.stays === "undelivered").length);
const reach = ref(SPENT_LIST_LIMIT);   // how many rows are drawn: asked for fifty at a time, so that the whole group is reached whatever its size
const listed = computed(() => props.branches.slice(0, reach.value));
const more = computed(() => Math.max(0, props.branches.length - reach.value));
const sum = computed(() => (props.report ? spentSummary(props.report, t) : ""));
const reasons: Record<string, () => string> = {
  undelivered: () => t("card.clone.spent.why.undelivered"), occupied: () => t("card.clone.spent.why.occupied"), missing: () => t("card.clone.spent.why.missing"),
  mute: () => t("card.clone.spent.why.mute"), rebase: () => t("card.clone.spent.why.rebase"), merge: () => t("card.clone.spent.why.merge"),
  conflict: () => t("card.clone.spent.why.conflict"), modified: () => t("card.clone.spent.why.modified"), changed: () => t("card.clone.spent.why.changed"),
  refused: () => t("card.clone.spent.why.refused"),
};
const whyOf = (why: string) => reasons[why]?.() ?? why;
</script>

<template>
  <section class="clone-spent" :data-empty="total ? undefined : ''" aria-labelledby="clone-spent-title" data-test="clone-spent">
    <header class="clone-spent__head">
      <UIcon name="i-lucide-brush-cleaning" class="icon-s" aria-hidden="true" />
      <div><h2 id="clone-spent-title" tabindex="-1" data-test="clone-spent-title">{{ t("card.clone.spent.title") }}</h2><small>{{ t("card.clone.spent.hint") }}</small></div>
      <span class="clone-spent__count" :aria-label="t('card.clone.spent.count', { n: total }, total)" data-test="clone-spent-count">{{ total }}</span>
    </header>
    <ul v-if="total" class="clone-spent__bullets">
      <li data-tone="ok" data-test="clone-spent-removable">✓ {{ t("card.clone.spent.removable", { n: removable }, removable) }}</li>
      <li v-if="undelivered" data-tone="warn" data-test="clone-spent-undelivered">{{ t("card.clone.spent.undelivered", { n: undelivered }, undelivered) }}</li>
    </ul>
    <div v-if="total" class="clone-spent__act">
      <UButton :label="t('card.clone.spent.clean', { n: clean ?? 0 }, clean ?? 0)" icon="i-lucide-brush-cleaning" color="primary" variant="soft" :loading="busy" :disabled="!can" data-test="clone-spent-clean" @click="emit('ask')" />
    </div>
    <UAlert v-if="failed" color="error" variant="subtle" :title="failed" data-test="clone-spent-failed" />
    <section v-if="report" class="clone-spent__report" aria-labelledby="clone-spent-report-title" data-test="clone-spent-report">
      <header>
        <h3 id="clone-spent-report-title" data-test="clone-spent-report-sum">{{ sum }}</h3>
        <UButton :label="t('card.clone.spent.report.close')" color="neutral" variant="ghost" size="xs" data-test="clone-spent-report-close" @click="emit('dismiss')" />
      </header>
      <ul v-if="report.kept.length" class="clone-spent__list">
        <li v-for="k in report.kept" :key="k.branch" class="clone-spent__row" data-test="clone-spent-report-row">
          <code :title="k.branch">{{ k.branch }}</code>
          <span v-if="k.card" class="clone-spent__card">#{{ k.card }}</span>
          <button v-if="k.worktree" type="button" class="clone-spent__path" :title="k.worktree" :aria-label="t('card.clone.spent.report.copy', { path: k.worktree })" data-test="clone-spent-report-path" @click="emit('copy', k.worktree)">{{ shortPath(k.worktree) }}</button>
          <span class="clone-spent__why" data-tone="warn" data-test="clone-spent-report-why">{{ whyOf(k.why) }}</span>
          <small v-if="k.said" class="clone-spent__said" data-test="clone-spent-report-said">{{ k.said }}</small>
        </li>
      </ul>
    </section>
    <button v-if="total" type="button" class="clone-spent__toggle" :aria-expanded="open" aria-controls="clone-spent-list" data-test="clone-spent-toggle" @click="open = !open">
      {{ open ? t("card.clone.spent.hide") : t("card.clone.spent.show") }}
    </button>
    <ul v-if="open && total" id="clone-spent-list" class="clone-spent__list" :aria-label="t('card.clone.spent.list')" data-test="clone-spent-list">
      <li v-for="b in listed" :key="b.name" class="clone-spent__row" data-test="clone-spent-row">
        <code :title="b.name">{{ b.name }}</code>
        <span v-if="b.card" class="clone-spent__card">#{{ b.card }}</span>
        <code class="clone-spent__path" :title="b.worktree">{{ shortPath(b.worktree) }}</code>
        <span v-if="b.stays" class="clone-spent__why" data-tone="warn" data-test="clone-spent-why">{{ whyOf(b.stays) }}</span>
      </li>
      <li v-if="more" class="clone-spent__more"><button type="button" class="clone-spent__toggle" data-test="clone-spent-more" @click="reach += SPENT_LIST_LIMIT">{{ t("card.clone.spent.more", { n: more }, more) }}</button></li>
    </ul>
  </section>
</template>
