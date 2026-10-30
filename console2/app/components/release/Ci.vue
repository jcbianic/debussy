<script setup lang="ts">
// CI finale : jusqu'à trois tours. Un tour rouge ouvre un incident au journal du post-mortem.
import { checksDone, ciDone, ciRed, gateLocked, reviewDone, type Release } from "~/utils/releases";
const props = defineProps<{ release: Release }>();
const R = L.releases.ci;
const rel = useReleases();
const s = computed(() => props.release.state);
const ro = computed(() => !!props.release.live);
const locked = computed(() => gateLocked(props.release, "ci", !(reviewDone(s.value) && checksDone(s.value))));
const rounds = computed(() => s.value.ci.rounds);
const slots = computed(() => Array.from({ length: s.value.ci.max }, (_, k) => rounds.value[k] ?? null));
const last = computed(() => rounds.value.at(-1));
</script>

<template>
  <section class="r-panel">
    <ReleaseLock v-if="locked" :text="L.releases.lock.ci" />
    <div class="r-phead"><div><h2>{{ R.title }}</h2><p>{{ R.intro }}</p></div>
      <button type="button" class="r-btn" data-k="main" :disabled="ro || locked || !!ciDone(s) || ciRed(s) >= s.ci.max" @click="rel.ci(release)">{{ rounds.length ? R.rerun : R.run }}</button></div>
    <div class="r-pbody">
      <div class="r-rounds"><template v-for="(r, k) in slots" :key="k">
        <div v-if="r" class="r-round" :data-r="r.result"><b>{{ R.round(k + 1, r.result) }}</b><span class="r-mono" style="font-size: 12px">{{ r.head }} · {{ r.duration }}</span><span style="font-size: 12px; color: var(--sk-ink2)">{{ r.result === "green" ? R.greenInfo : r.issue }}</span></div>
        <div v-else class="r-round" data-free><b>{{ R.roundFree(k + 1) }}</b><span style="font-size: 12px">{{ R.free }}</span></div></template></div>
      <pre v-if="!ro && last?.result === 'red'" class="r-log">{{ R.redLog(rel.versions.value[release.id] ?? "") }}</pre>
      <p v-if="ro && !rounds.length" class="r-cap">{{ L.releases.live.ciNone }}</p>
      <p v-if="ciDone(s)" style="color: var(--sk-ok); font-weight: 600; margin: 0">{{ R.ok }}</p>
    </div>
  </section>
</template>
