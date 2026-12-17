<script setup lang="ts">
// The region of a clone's spent group (ADR 0104 D3): it reads the clone by the page's own key (useCardClone: one timer), draws the worktrees of
// finished cards before the tree, and cleans them in one gesture: confirmation, report, the clone read again. No state goes up to the page:
// it gives the region its board, repository and filter, nothing else.
const props = defineProps<{ board: string; repository: string; query: string }>();
const el = ref<HTMLElement>();
const { spent, shown, removable, phase, asked, report, failed, live, can, ask, cancel, tidy, dismiss, copy } = useCardCloneSpent(toRef(props, "board"), toRef(props, "repository"), toRef(props, "query"), () => el.value);
</script>

<template>
  <div v-if="spent.length" ref="el">
    <CardCloneSpent :branches="shown" :all="spent" :total="spent.length" :clean="removable.length" :can="can" :busy="phase === 'busy'" :report="report" :failed="failed" @ask="ask" @dismiss="dismiss" @copy="copy" />
    <CardCloneSpentConfirm :open="phase === 'confirm' || phase === 'busy'" :removable="asked.removable" :kept="asked.kept" :busy="phase === 'busy'" @confirm="tidy" @cancel="cancel" />
    <p class="sr-only" role="status" aria-live="polite" data-test="clone-spent-live">{{ live }}</p>
  </div>
</template>
