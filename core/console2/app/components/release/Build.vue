<script setup lang="ts">
// Build : les cartes du jalon par étape. En direct, une carte avec PR ouvre sa fiche (/releases/<id>/build/<n>, GitHub y reste en lien) ;
// une carte « Cadrage » sans PR ouvre son issue sur GitHub (https://github.com/ seulement, filtré par buildCards).
import { gatesOf, type CardStep, type Release, type ReleaseCard } from "~/utils/releases";
const props = defineProps<{ release: Release }>();
const NuxtLink = resolveComponent("NuxtLink");
// En direct, une carte qui a une PR (numérique) ouvre la fiche interne ; sinon null.
const cardLink = (k: ReleaseCard) => (props.release.live && k.pr !== null && k.pr !== undefined ? `/releases/${encodeURIComponent(props.release.id)}/build/${k.pr}` : null);
const R = L.releases.build;
const s = computed(() => props.release.state);
const STEP_IDS: CardStep[] = ["framing", "awaiting-verdict", "building", "review", "landing", "delivered"];
const cols = computed(() => STEP_IDS.map((id) => ({ id, cards: s.value.cards.filter((c) => c.step === id) })));
const g = computed(() => gatesOf(s.value).find((x) => x.id === "build")!);
const short = (min: number) => (min < 60 ? `${Math.max(1, Math.round(min))} min` : min < 1440 ? `${Math.floor(min / 60)} h` : `${Math.floor(min / 1440)} j`);
const inFlight = computed(() => s.value.cards.filter((c) => ["building", "review", "landing"].includes(c.step)).length);
</script>

<template>
  <section class="r-panel">
    <ReleaseLock v-if="!release.live && !s.scope.frozen" :text="L.releases.lock.build" />
    <div class="r-phead"><div><h2>{{ R.title }}</h2><p>{{ R.intro }}</p></div>
      <div class="r-row"><span class="r-pill" data-t="ok">{{ R.deliveredN(g.a) }}</span><span class="r-pill" data-t="info">{{ R.inFlight(inFlight) }}</span><span class="r-pill" data-t="you">{{ R.toYouN(g.waiting ?? 0) }}</span></div></div>
    <div v-if="!s.cards.length" class="r-empty">{{ R.none }}</div>
    <div v-else class="r-cols">
      <div v-for="c in cols" :key="c.id" class="r-col"><h4><span>{{ R.steps[c.id] }}</span><span class="r-mono">{{ c.cards.length }}</span></h4>
        <component :is="cardLink(k) ? NuxtLink : k.url ? 'a' : 'button'" v-for="k in c.cards" :key="k.id" class="r-card" :data-you="k.needsYou || undefined"
          v-bind="cardLink(k) ? { to: cardLink(k) } : k.url ? { href: k.url, target: '_blank', rel: 'noopener noreferrer' } : { type: 'button' }">
          <span class="t">{{ k.title }}</span>
          <span class="m"><span class="r-dept">{{ k.dept }}</span><span v-if="k.issue" class="r-mono">#{{ k.issue }}</span><span v-if="k.pr" class="r-mono">PR #{{ k.pr }}</span></span>
          <span class="m"><span v-if="k.needsYou" class="r-pill" data-t="you">{{ L.releases.toYou }}</span><span v-if="k.session" class="r-pill" data-t="info"><span class="r-led" />{{ k.session }}</span><span v-if="!release.live">{{ k.step === "delivered" ? R.deliveredAgo : R.inStepSince }} {{ short(k.sinceMin) }}</span></span>
        </component>
        <span v-if="!c.cards.length" class="r-cap" style="padding: 4px">{{ R.noCard }}</span></div>
    </div>
  </section>
</template>
