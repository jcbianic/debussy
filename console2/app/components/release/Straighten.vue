<script setup lang="ts">
// Mise au carré : les contrôles lus sur GitHub, chacun avec sa correction.
import { checksDone, gateLocked, reviewDone, type Release } from "~/utils/releases";
import { fixAllChecks, fixCheck } from "~/utils/releaseOps";
const props = defineProps<{ release: Release }>();
const R = L.releases.straighten;
const s = computed(() => props.release.state);
const ro = computed(() => !!props.release.live);
const locked = computed(() => gateLocked(props.release, "straighten", !reviewDone(s.value)));
const ok = computed(() => s.value.checks.filter((c) => c.ok).length);
</script>

<template>
  <section class="r-panel">
    <ReleaseLock v-if="locked" :text="L.releases.lock.straighten" />
    <div class="r-phead"><div><h2>{{ R.title }}</h2><p>{{ R.intro }}</p></div>
      <div class="r-row"><span class="r-pill" :data-t="checksDone(s) ? 'ok' : 'info'">{{ R.greenN(ok, s.checks.length) }}</span><button type="button" class="r-btn" data-k="main" :disabled="ro || locked || checksDone(s) || !s.checks.length" @click="fixAllChecks(s)">{{ R.fixAll }}</button></div></div>
    <div class="r-pbody"><div v-if="s.checks.length" class="r-list">
      <div v-for="c in s.checks" :key="c.id" class="r-li"><span class="r-ic" :data-t="c.ok ? 'ok' : 'bad'">{{ c.ok ? "✓" : "✕" }}</span>
        <div><b>{{ c.title }}</b><div class="d">{{ c.detail }}<template v-if="!c.ok && c.fix"> · <span style="color: var(--sk-ink)">{{ R.correction }} : {{ c.fix }}</span></template></div></div>
        <span v-if="c.ok" class="r-pill" data-t="ok">{{ R.green }}</span><span v-else-if="ro" class="r-pill" data-t="warn">{{ L.releases.live.shipLevel.warn }}</span><button v-else type="button" class="r-btn" data-sm :disabled="locked" @click="fixCheck(s, c.id)">{{ R.fix }}</button></div></div>
      <div v-else class="r-empty">{{ R.empty }}</div></div>
  </section>
</template>
