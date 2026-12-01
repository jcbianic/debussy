<script setup lang="ts">
// The branches of a clone as a text list, in the order the brick gives (the ones at work first): each with its name, its distance to the
// trunk (↑ ahead, ↓ behind), its upstream, its worktree and what is read of it, and its last commit. It is the clone page's first drawing,
// and stays the list of « the other branches » once the tree is drawn. Presenter: it decides nothing (the side, the order and the choice are the brick's).
import { cloneWorktree, type CloneBranch } from "../../utils/cardClone.ts";
import { shortPath } from "../../../../../app/utils/format.ts";

defineProps<{ branches: readonly CloneBranch[]; label: string; now: number }>();
const { t } = useI18n();
const tongue = useTongue();
const { ago } = useFormat();
</script>

<template>
  <ul class="clone-list" :aria-label="label" data-test="clone-list">
    <li v-for="b in branches" :key="b.name" class="clone-row" :data-side="b.side" data-test="clone-branch">
      <span class="clone-row__name">
        <UIcon v-if="b.current" name="i-lucide-house" class="icon-s" :title="t('card.clone.current')" :aria-label="t('card.clone.current')" data-test="clone-current" />
        <code>{{ b.name }}</code>
      </span>
      <span class="clone-row__gap">
        <span :title="t('card.clone.ahead', { n: b.ahead })" data-test="clone-ahead">↑{{ b.ahead }}</span>
        <span :title="t('card.clone.behind', { n: b.behind })" data-test="clone-behind">↓{{ b.behind }}</span>
      </span>
      <span class="clone-row__upstream" data-test="clone-upstream">
        <span v-if="b.unpushed" :title="t('card.clone.unpushed', { n: b.unpushed })" data-tone="warn">⇡{{ b.unpushed }}</span>
        <span v-if="b.gone" data-tone="warn">{{ t("card.clone.gone") }}</span>
        <span v-else-if="!b.upstream">{{ t("card.clone.noUpstream") }}</span>
        <code v-else>{{ b.upstream }}</code>
      </span>
      <span class="clone-row__worktree" data-test="clone-worktree">
        <template v-if="b.worktree">
          <span v-if="b.state" class="clone-row__state" :data-tone="cloneWorktree(b.state, tongue).tone" :title="cloneWorktree(b.state, tongue).text">{{ cloneWorktree(b.state, tongue).glyph }}</span>
          <code :title="b.worktree">{{ shortPath(b.worktree) }}</code>
        </template>
      </span>
      <span class="clone-row__commit">
        <code>{{ b.commit }}</code>
        <span class="clone-row__subject">{{ b.subject }}</span>
        <time :datetime="b.committed_at">{{ ago(b.committed_at, now) }}</time>
      </span>
    </li>
  </ul>
</template>
