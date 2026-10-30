<script setup lang="ts">
// Notes de version : chaque puce est validée par Product ; une puce sans PR fusionnée bloque la release.
import { buildDone, gateLocked, notesDone, type Release } from "~/utils/releases";
import { setBullet } from "~/utils/releaseOps";
const props = defineProps<{ release: Release }>();
const R = L.releases.notes;
const s = computed(() => props.release.state);
const locked = computed(() => gateLocked(props.release, "notes", !buildDone(s.value)));
const ok = computed(() => s.value.bullets.filter((b) => b.verdict === "ok").length);
const words = (t: string) => t.split(/\s+/).length;
</script>

<template>
  <section class="r-panel">
    <ReleaseLock v-if="locked" :text="L.releases.lock.notes" />
    <div class="r-phead"><div><h2>{{ R.title }}</h2><p>{{ R.intro }}</p></div><span v-if="!release.live" class="r-pill" :data-t="notesDone(s) ? 'ok' : locked ? undefined : 'info'">{{ R.validatedN(ok, s.bullets.length) }}</span></div>
    <div v-if="release.live" class="r-pbody"><ReleaseChecks v-if="release.live.detail?.notes?.length" :checks="release.live.detail.notes" /><div v-else class="r-empty">{{ R.empty }}</div></div>
    <div v-else class="r-pbody"><div v-if="s.bullets.length" class="r-list">
      <div v-for="b in s.bullets" :key="b.id" class="r-li"><span class="r-ic" :data-t="b.verdict === 'ok' ? 'ok' : !b.pr ? 'bad' : undefined">{{ b.verdict === "ok" ? "✓" : !b.pr ? "✕" : "·" }}</span>
        <div><span>{{ b.text }}</span><div class="d"><template v-if="b.pr">{{ R.prMerged(b.pr) }}</template><span v-else style="color: var(--sk-bad)">{{ R.noPr }}</span> · {{ R.words(words(b.text)) }}</div></div>
        <div class="r-seg" role="group" :aria-label="R.verdictAria"><button type="button" :aria-pressed="b.verdict === 'ok'" :disabled="locked || !b.pr" @click="setBullet(s, b.id, 'ok')">{{ R.validate }}</button><button type="button" :aria-pressed="b.verdict === 'no'" :disabled="locked" @click="setBullet(s, b.id, 'no')">{{ R.remove }}</button></div></div></div>
      <div v-else class="r-empty">{{ R.empty }}</div>
      <div class="r-row"><span class="r-pill">{{ R.fr }}</span><span class="r-pill">{{ R.en }}</span></div></div>
  </section>
</template>
