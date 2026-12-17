<script setup lang="ts">
// The spent group of a clone (card 554, *à nettoyer*): the worktrees of finished cards. Its count, two bullets (what may go, what was closed
// without delivery) and the list on demand: branch, card, path, and why it stays when it does. Presenter: the brick chose the branches and said
// why one stays (`stays`); nothing is computed here but the cut of the list.
import { SPENT_LIST_LIMIT, type CloneBranch } from "../../utils/cardClone.ts";
import { shortPath } from "../../../../../app/utils/format.ts";

const props = defineProps<{ branches: readonly CloneBranch[]; total: number; all?: readonly CloneBranch[] }>();
const { t } = useI18n();
const open = ref(false);
const group = computed(() => props.all ?? props.branches);
const removable = computed(() => group.value.filter((b) => !b.stays).length);
const undelivered = computed(() => group.value.filter((b) => b.stays === "undelivered").length);
const listed = computed(() => props.branches.slice(0, SPENT_LIST_LIMIT));
const more = computed(() => Math.max(0, props.branches.length - SPENT_LIST_LIMIT));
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
    <button v-if="total" type="button" class="clone-spent__toggle" :aria-expanded="open" aria-controls="clone-spent-list" data-test="clone-spent-toggle" @click="open = !open">
      {{ open ? t("card.clone.spent.hide") : t("card.clone.spent.show") }}
    </button>
    <ul v-if="open && total" id="clone-spent-list" class="clone-spent__list" :aria-label="t('card.clone.spent.list')" data-test="clone-spent-list">
      <li v-for="b in listed" :key="b.name" class="clone-spent__row" data-test="clone-spent-row">
        <code :title="b.name">{{ b.name }}</code>
        <span v-if="b.card" class="clone-spent__card">#{{ b.card }}</span>
        <code class="clone-spent__path" :title="b.worktree">{{ shortPath(b.worktree) }}</code>
        <span v-if="b.stays" class="clone-spent__why" data-tone="warn" data-test="clone-spent-why">{{ t("card.clone.spent.why.undelivered") }}</span>
      </li>
      <li v-if="more" class="clone-spent__more" data-test="clone-spent-more">{{ t("card.clone.spent.more", { n: more }, more) }}</li>
    </ul>
  </section>
</template>
