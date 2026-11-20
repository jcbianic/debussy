<script setup lang="ts">
// What a UTC day of the digest did, in a line: the cards that moved, the verdicts (green, sent back), those delivered and closed, and the
// waits for the Director that began (how many, the longest). Used by the rhythm's rows and by the frieze's day headers.
import type { JournalDigestDay } from "~/utils/journal";

const props = defineProps<{ day: JournalDigestDay }>();
const { t } = useI18n();
const tongue = useTongue();
const delivered = computed(() => props.day.ended.filter((e) => e.end === "success").length);
const closed = computed(() => props.day.ended.length - delivered.value);
</script>

<template>
  <span class="journal-facts">
    <span :title="t('shell.journal.facts.movedTitle')"><UIcon name="i-lucide-milestone" />{{ t('shell.journal.facts.moved', { n: day.moved.length }) }}</span>
    <span class="journal-facts__ok" :title="t('shell.journal.facts.greenTitle')"><UIcon name="i-lucide-check" />{{ day.green.length }}</span>
    <span class="journal-facts__bad" :title="t('shell.journal.facts.sentBackTitle')"><UIcon name="i-lucide-x" />{{ day.not_green.length }}</span>
    <span :title="t('shell.journal.facts.endedTitle')"><UIcon name="i-lucide-flag" />{{ t('shell.journal.delivered', { n: delivered }) }}<template v-if="closed">{{ t('shell.journal.facts.closed', { n: closed }) }}</template></span>
    <span v-if="day.waits" class="journal-facts__wait" :title="t('shell.journal.facts.longest', { duration: journalDuration(day.longest, tongue) })"><UIcon name="i-lucide-clock" />{{ t('shell.journal.facts.waits', { n: day.waits, duration: journalDuration(day.longest, tongue) }) }}</span>
  </span>
</template>
