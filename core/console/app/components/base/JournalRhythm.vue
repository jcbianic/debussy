<script setup lang="ts">
import type { JournalDigest } from "~/utils/journal";

const props = defineProps<{ digest: JournalDigest; clock: () => number }>();
const { t } = useI18n();
const tongue = useTongue();
const { zone } = useFormat();
const open = defineModel<boolean>("open", { default: true });
const emit = defineEmits<{ day: [day: string] }>();
/** The days' names, from the page's clock: a tick draws them again only when the day changes. */
const labels = computed<string[]>((before) => keepSame(before, props.digest.days.map((d) => dayLabel(d.day, props.clock(), zone.value, tongue.value))));
const maxHour = computed(() => Math.max(0, ...props.digest.days.flatMap((d) => d.hours)));
const maxTotal = computed(() => Math.max(1, ...props.digest.days.map((d) => d.facts + d.traces)));
</script>

<template>
  <BaseFold v-model:open="open" name="journal-rhythm" :title="t('shell.journal.rhythm.title')" icon="i-lucide-activity" class="journal-rhythm">
    <p class="journal-rhythm__legend">{{ t('shell.journal.rhythm.legend') }}</p>
    <button v-for="(d, i) in digest.days" :key="d.day" type="button" class="journal-rhythm__day" data-test="journal-rhythm-day" :data-day="d.day" :disabled="!d.facts && !d.traces" :title="d.facts || d.traces ? t('shell.journal.rhythm.go') : t('shell.journal.rhythm.none')" @click="emit('day', d.day)">
      <span class="journal-rhythm__label">{{ labels[i] }}</span>
      <BaseJournalHeat :hours="d.hours" :max="maxHour" />
      <span class="journal-rhythm__volume">
        <span class="journal-rhythm__bar" :style="{ width: `${Math.max(4, ((d.facts + d.traces) / maxTotal) * 100)}%` }"><i :style="{ flex: d.facts }" /><i data-trace :style="{ flex: d.traces }" /></span>
        <span class="num">{{ d.facts + d.traces }}</span>
      </span>
      <BaseJournalFacts :day="d" />
    </button>
  </BaseFold>
</template>
