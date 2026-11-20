<script setup lang="ts">
// The glance of a journal's scope for one UTC day (« Aujourd'hui »), read from the digest alone, whatever the page's filters: how many
// cards changed state, which were judged (green or sent back), which were delivered or closed, and what waits for the Director now
// (pink; with today's waits and the longest). Each number is a link where the page says (`ownerTo`, an owner's address to a path; none:
// the number alone). Nothing is read or written here.
import type { JournalDigest, JournalOwnerRef } from "~/utils/journal";

const props = defineProps<{ digest: JournalDigest; day: string; now: number; ownerTo?: (owner: string) => string }>();
const { zone } = useFormat();
const t = computed(() => journalToday(props.digest, props.day));
const plural = (n: number, one: string, many: string) => (n > 1 ? many : one);
/** What an owner is called in a chip: a card by its number, anything else by its name. */
const chip = (o: JournalOwnerRef) => (o.owner.startsWith("card:") ? `n° ${o.owner.slice(5)}` : o.name || o.owner.split(":").slice(1).join(":"));
const since = (iso: string) => journalDuration(Math.max(0, (props.now - Date.parse(iso)) / 1000));
</script>

<template>
  <section class="journal-today" aria-label="Aujourd'hui" data-test="journal-today">
    <div class="journal-today__grid">
    <header>
      <span class="journal-today__title">{{ dayLabel(day, now, zone) }}</span>
      <span>{{ t.lines }} {{ plural(t.lines, "ligne", "lignes") }}, dont {{ t.traces }} {{ t.traces > 1 ? "dépôts et points d'avancement" : "dépôt ou point d'avancement" }}</span>
    </header>
    <div data-test="journal-today-moved">
      <b class="num">{{ t.moved.length }}</b><span>{{ plural(t.moved.length, "a changé d'état", "ont changé d'état") }}</span>
      <p><template v-for="o in t.moved" :key="o.owner"><NuxtLink v-if="ownerTo?.(o.owner)" :to="ownerTo(o.owner)" :title="o.name">{{ chip(o) }}</NuxtLink><span v-else :title="o.name">{{ chip(o) }}</span></template></p>
    </div>
    <div data-test="journal-today-verdicts">
      <b class="num">{{ t.green.length + t.notGreen.length }}</b><span>{{ plural(t.green.length + t.notGreen.length, "verdict", "verdicts") }} · {{ t.green.length }} {{ plural(t.green.length, "vert", "verts") }} · {{ t.notGreen.length }} {{ plural(t.notGreen.length, "renvoyé", "renvoyés") }}</span>
      <p>
        <template v-for="o in t.green" :key="`g${o.owner}`"><NuxtLink v-if="ownerTo?.(o.owner)" :to="ownerTo(o.owner)" :title="o.name" data-tone="ok">{{ chip(o) }}</NuxtLink><span v-else :title="o.name" data-tone="ok">{{ chip(o) }}</span></template>
        <template v-for="o in t.notGreen" :key="`b${o.owner}`"><NuxtLink v-if="ownerTo?.(o.owner)" :to="ownerTo(o.owner)" :title="o.name" data-tone="bad">{{ chip(o) }}</NuxtLink><span v-else :title="o.name" data-tone="bad">{{ chip(o) }}</span></template>
      </p>
    </div>
    <div data-test="journal-today-ended">
      <b class="num">{{ t.delivered.length + t.closed.length }}</b><span>{{ t.delivered.length }} {{ plural(t.delivered.length, "livrée", "livrées") }} · {{ t.closed.length }} {{ plural(t.closed.length, "fermée", "fermées") }}</span>
      <p>
        <template v-for="o in [...t.delivered, ...t.closed]" :key="o.owner"><NuxtLink v-if="ownerTo?.(o.owner)" :to="ownerTo(o.owner)" :title="o.name">{{ chip(o) }}</NuxtLink><span v-else :title="o.name">{{ chip(o) }}</span></template>
      </p>
    </div>
    <div class="journal-today__wait" data-test="journal-today-waiting" :data-empty="t.waiting.length ? undefined : 'true'">
      <b class="num">{{ t.waiting.length }}</b>
      <span v-if="t.waiting.length">{{ plural(t.waiting.length, "vous attend", "vous attendent") }} maintenant<template v-if="t.waits"> · aujourd'hui, {{ t.waits }} {{ plural(t.waits, "attente", "attentes") }}, la plus longue {{ journalDuration(t.longest) }}</template></span>
      <span v-else>personne ne vous attend<template v-if="t.waits"> · aujourd'hui, {{ t.waits }} {{ plural(t.waits, "attente", "attentes") }}, la plus longue {{ journalDuration(t.longest) }}</template></span>
      <p><template v-for="w in t.waiting" :key="`${w.owner}${w.since}`"><NuxtLink v-if="ownerTo?.(w.owner)" :to="ownerTo(w.owner)" :title="`${w.name} : ${w.what.join(', ')}`" data-tone="wait">{{ chip(w) }} <small>depuis {{ since(w.since) }}</small></NuxtLink><span v-else :title="`${w.name} : ${w.what.join(', ')}`" data-tone="wait">{{ chip(w) }} <small>depuis {{ since(w.since) }}</small></span></template></p>
    </div>
    </div>
  </section>
</template>
