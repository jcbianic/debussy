<script setup lang="ts">
// The glance of a journal's scope for one UTC day (« Aujourd'hui »), read from the digest alone, whatever the page's filters: how many
// cards changed state, which were judged (green or sent back), which were delivered or closed, and what waits for the Director now
// (pink; with today's waits and the longest). Each number is a link where the page says (`ownerTo`, an owner's address to a path; none:
// the number alone). Nothing is read or written here.
import type { JournalDigest, JournalOwnerRef } from "~/utils/journal";

const props = defineProps<{ digest: JournalDigest; day: string; clock: () => number; ownerTo?: (owner: string) => string }>();
const { t } = useI18n();
const tongue = useTongue();
const today = computed(() => journalToday(props.digest, props.day));
const { zone } = useFormat();
/** What an owner is called in a chip: a card by its number, anything else by its name. */
const chip = (o: JournalOwnerRef) => (o.owner.startsWith("card:") ? t("shell.journal.cardRef", { id: o.owner.slice(5) }) : o.name || o.owner.split(":").slice(1).join(":"));
const since = (iso: string) => journalDuration(Math.max(0, (props.clock() - Date.parse(iso)) / 1000), tongue.value);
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
      <p><template v-for="o in today.moved" :key="o.owner"><NuxtLink v-if="ownerTo?.(o.owner)" :to="ownerTo(o.owner)" :title="o.name">{{ chip(o) }}</NuxtLink><span v-else :title="o.name">{{ chip(o) }}</span></template></p>
    </div>
    <div data-test="journal-today-verdicts">
      <b class="num">{{ today.green.length + today.notGreen.length }}</b><span>{{ t('shell.journal.glance.verdicts', { verdicts: t('shell.journal.glance.verdict', { n: today.green.length + today.notGreen.length }), green: t('shell.journal.glance.green', { n: today.green.length }), sent: t('shell.journal.glance.sentBack', { n: today.notGreen.length }) }) }}</span>
      <p>
        <template v-for="o in today.green" :key="`g${o.owner}`"><NuxtLink v-if="ownerTo?.(o.owner)" :to="ownerTo(o.owner)" :title="o.name" data-tone="ok">{{ chip(o) }}</NuxtLink><span v-else :title="o.name" data-tone="ok">{{ chip(o) }}</span></template>
        <template v-for="o in today.notGreen" :key="`b${o.owner}`"><NuxtLink v-if="ownerTo?.(o.owner)" :to="ownerTo(o.owner)" :title="o.name" data-tone="bad">{{ chip(o) }}</NuxtLink><span v-else :title="o.name" data-tone="bad">{{ chip(o) }}</span></template>
      </p>
    </div>
    <div data-test="journal-today-ended">
      <b class="num">{{ today.delivered.length + today.closed.length }}</b><span>{{ t('shell.journal.glance.ended', { delivered: t('shell.journal.delivered', { n: today.delivered.length }), closed: t('shell.journal.closed', { n: today.closed.length }) }) }}</span>
      <p>
        <template v-for="o in [...today.delivered, ...today.closed]" :key="o.owner"><NuxtLink v-if="ownerTo?.(o.owner)" :to="ownerTo(o.owner)" :title="o.name">{{ chip(o) }}</NuxtLink><span v-else :title="o.name">{{ chip(o) }}</span></template>
      </p>
    </div>
    <div class="journal-today__wait" data-test="journal-today-waiting" :data-empty="today.waiting.length ? undefined : 'true'">
      <b class="num">{{ today.waiting.length }}</b>
      <span v-if="today.waiting.length">{{ t('shell.journal.glance.waiting', { n: today.waiting.length }) }}<template v-if="today.waits"> {{ t('shell.journal.glance.waitsToday', { n: today.waits, duration: journalDuration(today.longest, tongue) }) }}</template></span>
      <span v-else>{{ t('shell.journal.glance.nobody') }}<template v-if="today.waits"> {{ t('shell.journal.glance.waitsToday', { n: today.waits, duration: journalDuration(today.longest, tongue) }) }}</template></span>
      <p><template v-for="w in today.waiting" :key="`${w.owner}${w.since}`"><NuxtLink v-if="ownerTo?.(w.owner)" :to="ownerTo(w.owner)" :title="`${w.name} : ${w.what.join(', ')}`" data-tone="wait">{{ chip(w) }} <small>{{ t('shell.journal.glance.sinceWhen', { duration: sinceTexts[w.since] }) }}</small></NuxtLink><span v-else :title="`${w.name} : ${w.what.join(', ')}`" data-tone="wait">{{ chip(w) }} <small>{{ t('shell.journal.glance.sinceWhen', { duration: sinceTexts[w.since] }) }}</small></span></template></p>
    </div>
    </div>
  </section>
</template>
