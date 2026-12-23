<script setup lang="ts">
import type { JournalDigest, JournalFilter } from "~/utils/journal";

const props = defineProps<{ digest: JournalDigest; day: string; clock: () => number; ownerTo?: (owner: string) => string; titled?: boolean; moreTo?: (what: JournalFilter | "waiting") => string }>();   // `titled`: the page mixes boards, so a card is named by its title; `moreTo`: where the rest of a line is, which keeps it to `SHOWN` chips
const SHOWN = 6;
const { t } = useI18n();
const tongue = useTongue();
const today = computed(() => journalToday(props.digest, props.day));
const { zone } = useFormat();
const since = (iso: string) => journalDuration(Math.max(0, (props.clock() - Date.parse(iso)) / 1000), tongue.value);
const boxes = computed(() => {
  const cut = <T,>(all: T[]) => ({ shown: props.moreTo ? all.slice(0, SHOWN) : all, rest: props.moreTo ? Math.max(0, all.length - SHOWN) : 0 });
  const { moved, green, notGreen, delivered, closed, waiting } = today.value;
  return { moved: cut(moved), verdicts: cut([...green.map((of) => ({ of, tone: "ok" as const })), ...notGreen.map((of) => ({ of, tone: "bad" as const }))]), ended: cut([...delivered, ...closed]), waiting: cut(waiting) };
});
/** What the glance says of time, from the page's clock, drawn again only when it changes: the day's name, and how long each wait has lasted. */
const title = computed(() => dayLabel(props.day, props.clock(), zone.value, tongue.value));
const sinceTexts = computed<Record<string, string>>((before) => keepSame(before, Object.fromEntries(today.value.waiting.map((w) => [w.since, since(w.since)]))));
</script>

<template>
  <section class="journal-today" :aria-label="t('shell.journal.today')" data-test="journal-today">
    <div class="journal-today__grid">
    <header>
      <span class="journal-today__title">{{ title }}</span>
      <span>{{ t('shell.journal.glance.summary', { lines: t('shell.journal.glance.lines', { n: today.lines }), traces: t('shell.journal.glance.traces', { n: today.traces }) }) }}</span>
    </header>
    <div data-test="journal-today-moved">
      <b class="num">{{ today.moved.length }}</b><span>{{ t('shell.journal.glance.moved', { n: today.moved.length }) }}</span>
      <p><BaseJournalChip v-for="o in boxes.moved.shown" :key="o.owner" :of="o" :to="ownerTo?.(o.owner)" :titled="titled" /><NuxtLink v-if="boxes.moved.rest" :to="moreTo!('states')" class="journal-today__rest" data-test="journal-today-rest">{{ t('shell.journal.glance.others', { n: boxes.moved.rest }) }}</NuxtLink></p>
    </div>
    <div data-test="journal-today-verdicts">
      <b class="num">{{ today.green.length + today.notGreen.length }}</b><span>{{ t('shell.journal.glance.verdicts', { verdicts: t('shell.journal.glance.verdict', { n: today.green.length + today.notGreen.length }), green: t('shell.journal.glance.green', { n: today.green.length }), sent: t('shell.journal.glance.sentBack', { n: today.notGreen.length }) }) }}</span>
      <p><BaseJournalChip v-for="v in boxes.verdicts.shown" :key="`${v.tone}${v.of.owner}`" :of="v.of" :to="ownerTo?.(v.of.owner)" :titled="titled" :tone="v.tone" /><NuxtLink v-if="boxes.verdicts.rest" :to="moreTo!('verdicts')" class="journal-today__rest" data-test="journal-today-rest">{{ t('shell.journal.glance.others', { n: boxes.verdicts.rest }) }}</NuxtLink></p>
    </div>
    <div data-test="journal-today-ended">
      <b class="num">{{ today.delivered.length + today.closed.length }}</b><span>{{ t('shell.journal.glance.ended', { delivered: t('shell.journal.delivered', { n: today.delivered.length }), closed: t('shell.journal.closed', { n: today.closed.length }) }) }}</span>
      <p><BaseJournalChip v-for="o in boxes.ended.shown" :key="o.owner" :of="o" :to="ownerTo?.(o.owner)" :titled="titled" /><NuxtLink v-if="boxes.ended.rest" :to="moreTo!('states')" class="journal-today__rest" data-test="journal-today-rest">{{ t('shell.journal.glance.others', { n: boxes.ended.rest }) }}</NuxtLink></p>
    </div>
    <div class="journal-today__wait" data-test="journal-today-waiting" :data-empty="today.waiting.length ? undefined : 'true'">
      <b class="num">{{ today.waiting.length }}</b>
      <span v-if="today.waiting.length">{{ t('shell.journal.glance.waiting', { n: today.waiting.length }) }}<template v-if="today.waits">{{ " " }}{{ t('shell.journal.glance.waitsToday', { n: today.waits, duration: journalDuration(today.longest, tongue) }) }}</template></span>
      <span v-else>{{ t('shell.journal.glance.nobody') }}<template v-if="today.waits">{{ " " }}{{ t('shell.journal.glance.waitsToday', { n: today.waits, duration: journalDuration(today.longest, tongue) }) }}</template></span>
      <p><BaseJournalChip v-for="w in boxes.waiting.shown" :key="`${w.owner}${w.since}`" :of="w" :to="ownerTo?.(w.owner)" :titled="titled" tone="wait" :what="w.what.join(', ')" :since="sinceTexts[w.since]" /><NuxtLink v-if="boxes.waiting.rest" :to="moreTo!('waiting')" class="journal-today__rest" data-test="journal-today-rest">{{ t('shell.journal.glance.others', { n: boxes.waiting.rest }) }}</NuxtLink></p>
    </div>
    </div>
  </section>
</template>
