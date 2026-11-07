<script setup lang="ts">
// Publication : l'image construite depuis main, poussée, déployée, vérifiée. À la demande du Directeur, après la fusion.
import type { Release } from "~/utils/releases";
const props = defineProps<{ release: Release }>();
const R = L.releases.publish;
const rel = useReleases();
const s = computed(() => props.release.state);
const version = computed(() => rel.versions.value[props.release.id] ?? "");
const locked = computed(() => !s.value.merged);
const ro = computed(() => !!props.release.live);
const pb = computed(() => s.value.publish);
const tone = (st: string) => (st === "done" ? "ok" : st === "run" ? "info" : undefined);
</script>

<template>
  <section class="r-panel">
    <ReleaseLock v-if="locked && !ro" :text="L.releases.lock.publish" />
    <div class="r-phead"><div><h2>{{ R.title }}</h2><p>{{ R.intro }}</p></div>
      <button type="button" class="r-btn" data-k="human" :disabled="ro || locked || pb.running || pb.done" @click="rel.publish(release)">{{ pb.done ? R.published : pb.running ? R.running : R.publish }}</button></div>
    <div v-if="ro" class="r-pbody"><p class="r-cap" style="margin: 0">{{ L.releases.live.noPublish }}</p><p v-if="release.merged" style="margin: 0; color: var(--sk-ok); font-weight: 600">{{ L.releases.live.mergedNote }}</p></div>
    <div v-else class="r-pbody"><div class="r-list"><div v-for="x in pb.steps" :key="x.label" class="r-li"><span class="r-ic" :data-t="x.state === 'done' ? 'ok' : undefined">{{ x.state === "done" ? "✓" : x.state === "run" ? "…" : "·" }}</span><b style="font-weight: 500">{{ x.label }}</b><span class="r-pill" :data-t="tone(x.state)">{{ R.state[x.state] }}</span></div></div>
      <dl class="r-kv"><dt>{{ R.image }}</dt><dd class="r-mono">registry/product:{{ version }}</dd><dt>{{ R.source }}</dt><dd class="r-mono">main@{{ s.merged ? "e9b02c4" : "—" }} ({{ R.squash(version) }})</dd><dt>{{ R.target }}</dt><dd>{{ R.targetValue }}</dd></dl>
      <p v-if="pb.done" style="color: var(--sk-ok); font-weight: 600; margin: 0">{{ R.online(version) }}</p></div>
  </section>
</template>
