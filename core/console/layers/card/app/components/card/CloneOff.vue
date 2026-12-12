<script setup lang="ts">
// The off-circuit group of a clone (card 472): the branches with a worktree made by hand, no card, and work ahead of an upstream that still
// exists, as a flat list before the tree. A row is a branch and what to do with it: arm its open pull request into a card, or the gesture that
// gets it one. Presenter: the brick chose the branches and their order, GitHub's answer (`armable`, `pullsWhy`) is read; the region acts.
import { cloneOffAction, cloneWorktree, type CloneBranch } from "../../utils/cardClone.ts";
import { shortPath } from "../../../../../app/utils/format.ts";

/** What the region says of a branch it is arming, or has armed: busy, done (the card), or failed (why). */
export type CloneOffRow = { phase: "busy" } | { phase: "done"; card: number } | { phase: "failed"; why: string };

defineProps<{ branches: readonly CloneBranch[]; total: number; pullsWhy: string; stale: boolean; now: number; rows: Readonly<Record<string, CloneOffRow>> }>();
const emit = defineEmits<{ arm: [branch: string]; copy: [path: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const { ago } = useFormat();
</script>

<template>
  <section class="clone-off" :data-empty="total ? undefined : ''" aria-labelledby="clone-off-title" data-test="clone-off">
    <header class="clone-off__head">
      <UIcon name="i-lucide-unplug" class="icon-s" aria-hidden="true" />
      <div><h2 id="clone-off-title" tabindex="-1" data-test="clone-off-title">{{ t("card.clone.off.title") }}</h2><small>{{ t("card.clone.off.hint") }}</small></div>
      <span class="clone-off__count" :aria-label="t('card.clone.off.count', { n: total }, total)" data-test="clone-off-count">{{ total }}</span>
    </header>
    <p v-if="pullsWhy && total" class="clone-off__note" data-test="clone-off-unknown"><UIcon name="i-lucide-unplug" class="icon-s" aria-hidden="true" />{{ t("card.clone.off.unknown", { why: pullsWhy }) }}</p>
    <ul v-if="total" class="clone-off__list" :aria-label="t('card.clone.off.list')" data-test="clone-off-list">
      <li v-for="b in branches" :key="b.name" class="clone-off__row" :data-done="rows[b.name]?.phase === 'done' ? '' : undefined" :data-name="b.name" data-test="clone-off-row">
        <span class="clone-off__name">
          <code :title="b.name">{{ b.name }}</code>
          <span class="clone-off__subject">{{ b.subject }}</span>
          <span v-if="!b.own" class="clone-off__foreign" :title="t('card.clone.off.foreign', { upstream: b.upstream })" data-test="clone-off-foreign">◌ {{ b.upstream }}</span>
        </span>
        <span class="clone-off__gap">
          <span data-tone="info" :title="t('card.clone.ahead', { n: b.ahead })" data-test="clone-ahead">↑{{ b.ahead }}</span>
          <span data-tone="warn" :title="t('card.clone.behind', { n: b.behind })" data-test="clone-behind">↓{{ b.behind }}</span>
        </span>
        <span class="clone-off__worktree" data-test="clone-worktree">
          <span v-if="b.state" class="clone-off__tag" :title="cloneWorktree(b.state, tongue).text"><span :data-tone="cloneWorktree(b.state, tongue).tone">{{ cloneWorktree(b.state, tongue).glyph }}</span><code :title="b.worktree">{{ shortPath(b.worktree) }}</code></span>
        </span>
        <time :datetime="b.committed_at">{{ ago(b.committed_at, now) }}</time>
        <span class="clone-off__act">
          <template v-if="rows[b.name]?.phase === 'done'">
            <span class="clone-off__done" data-test="clone-off-done"><UIcon name="i-lucide-circle-check" class="icon-s" aria-hidden="true" /><NuxtLink :to="cardPath({ id: (rows[b.name] as { card: number }).card })">#{{ (rows[b.name] as { card: number }).card }}</NuxtLink></span>
          </template>
          <template v-else-if="b.armable">
            <a class="clone-off__pr" :href="b.armable.url" target="_blank" rel="noopener" :title="t('card.clone.off.pull', { n: b.armable.number })" data-test="clone-off-pull"><UIcon name="i-lucide-git-pull-request" class="icon-s" aria-hidden="true" />#{{ b.armable.number }}</a>
            <span v-if="b.own && b.unpushed" class="clone-off__unpushed" data-tone="warn" :title="t('card.clone.off.unpushed', { n: b.unpushed }, b.unpushed)" data-test="clone-off-unpushed">⇡{{ b.unpushed }}</span>
            <button v-if="cloneOffAction(b, pullsWhy) === 'arm'" type="button" class="clone-off__arm" :disabled="stale || rows[b.name]?.phase === 'busy'" :aria-busy="rows[b.name]?.phase === 'busy' ? 'true' : undefined" :aria-label="t('card.clone.off.armLabel', { branch: b.name, n: b.armable.number })" :title="t('card.clone.off.armTitle', { n: b.armable.number })" data-test="clone-off-arm" @click="emit('arm', b.name)">
              <UIcon :name="rows[b.name]?.phase === 'busy' ? 'i-lucide-loader-circle' : 'i-lucide-ticket-plus'" class="icon-s" aria-hidden="true" />{{ rows[b.name]?.phase === "busy" ? t("card.clone.off.arming") : t("card.clone.off.arm") }}
            </button>
            <span v-else-if="cloneOffAction(b, pullsWhy) === 'held'" class="clone-off__held" data-test="clone-off-held">{{ t("card.clone.off.held", { n: b.armable.number, card: b.armable.card ?? 0 }) }} <NuxtLink v-if="b.armable.card" :to="cardPath({ id: b.armable.card })">#{{ b.armable.card }}</NuxtLink></span>
            <span v-else class="clone-off__held" data-test="clone-off-refused">{{ t("card.clone.off.refused", { n: b.armable.number, why: b.armable.why }) }}</span>
          </template>
          <span v-else-if="cloneOffAction(b, pullsWhy) === 'none'" class="clone-off__gesture" role="img" :aria-label="t('card.clone.off.gesture')" :title="t('card.clone.off.gesture')" data-test="clone-off-gesture">
            <UIcon name="i-lucide-upload" class="icon-s" /><UIcon name="i-lucide-chevron-right" class="clone-off__sep" /><UIcon name="i-lucide-git-pull-request-draft" class="icon-s" /><UIcon name="i-lucide-chevron-right" class="clone-off__sep" /><UIcon name="i-lucide-ticket-plus" class="icon-s" />
            <button type="button" class="clone-off__copy" :aria-label="t('card.clone.off.copy', { branch: b.name })" :title="t('card.clone.off.copy', { branch: b.name })" data-test="clone-off-copy" @click="emit('copy', b.worktree)"><UIcon name="i-lucide-copy" class="icon-s" /></button>
          </span>
        </span>
        <p v-if="rows[b.name]?.phase === 'failed'" class="clone-off__error" role="alert" data-test="clone-off-error">
          <UIcon name="i-lucide-ban" class="icon-s" aria-hidden="true" />{{ t("card.clone.off.failed", { why: (rows[b.name] as { why: string }).why }) }}
          <button type="button" @click="emit('arm', b.name)">{{ t("card.clone.off.retry") }}</button>
        </p>
      </li>
    </ul>
    <p v-else class="clone-off__empty" data-test="clone-off-empty"><UIcon name="i-lucide-check" class="icon-s" aria-hidden="true" />{{ t("card.clone.off.empty") }}</p>
  </section>
</template>
