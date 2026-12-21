<script setup lang="ts">
// Region (ADR 0104 D3): reads the clone by the page's own key (useCardClone: one timer). No state goes up to the page.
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
