<script setup lang="ts">
// Une release et sa porte ouverte : l'en-tête (chiffres, « À toi », parcours) reste, l'écran de la porte change.
import { GATE_ORDER, type GateId } from "~/utils/releases";
import { deliverAll, greenToMain } from "~/utils/releaseOps";
import { RELEASE_LINE_META, lineCommand } from "~/utils/switches";
import { releaseLine } from "../../../../contract-guildery/releases";
const route = useRoute();
const rel = useReleases();
const release = computed(() => rel.byId(String(route.params.id)));
const R = L.releases;
// La ligne de production de la release (`line-set release:<version>`, operating/RELEASE_OFF/<version>) : le même interrupteur que Réglages › Interrupteurs ; absente si la release n'est pas ouverte.
const sw = useSwitches();
const line = computed(() => sw.view.value?.lines.find((l) => l.line === releaseLine(String(route.params.id))));
const asking = ref(false);
const toast = useToast();
async function toggleLine(enabled: boolean) {
  if (!line.value) return;
  if (!enabled && !asking.value) { asking.value = true; return; }
  asking.value = false;
  const r = await sw.act(line.value.line, lineCommand(line.value.line, enabled));
  if (!r.ok) toast.add({ title: L.switches.failed, description: r.error.message, icon: "i-lucide-triangle-alert", color: "warning" });
}
// Une release lue au cœur : son détail se charge à l'ouverture et à chaque changement de la liste (la liste est relue en continu).
watch(() => [route.params.id, rel.rev.value, rel.live.value], () => { if (rel.live.value) rel.loadDetail(String(route.params.id)); }, { immediate: true });
const detailFailed = computed(() => rel.detailError.value[String(route.params.id)] ?? "");
const gate = computed(() => String(route.params.gate) as GateId);
const known = computed(() => GATE_ORDER.includes(gate.value));
useHead(() => ({ title: `${release.value ? rel.versions.value[release.value.id] : "Release"} · ${L.releases.gateName[gate.value] ?? ""} · Debussy` }));
const pane = { scope: resolveComponent("ReleaseScope"), grill: resolveComponent("ReleaseGrill"), build: resolveComponent("ReleaseBuild"), review: resolveComponent("ReleaseReview"), straighten: resolveComponent("ReleaseStraighten"), ci: resolveComponent("ReleaseCi"), notes: resolveComponent("ReleaseNotes"), ship: resolveComponent("ReleaseShip"), publish: resolveComponent("ReleasePublish"), postmortem: resolveComponent("ReleasePostmortem") };
</script>

<template>
  <template v-if="release && known">
    <div v-if="line" class="r-row" role="group" :aria-label="L.switches.releaseLine" :data-off="!line.enabled || undefined">
      <b v-if="!line.enabled" role="status">{{ L.switches.releasePaused }}</b>
      <span v-if="!line.enabled" class="r-cap">{{ line.text }}<template v-if="line.since"> · {{ L.switches.since(new Date(line.since).toLocaleString("fr-FR", { weekday: "short", hour: "2-digit", minute: "2-digit" })) }}</template></span>
      <span v-if="asking" class="r-cap" role="alert">{{ RELEASE_LINE_META.confirm }}</span>
      <template v-if="line.enabled && asking">
        <button type="button" class="r-btn" data-sm :disabled="sw.busy.value[line.line]" @click="toggleLine(false)">{{ L.switches.confirm }}</button>
        <button type="button" class="r-btn" data-sm @click="asking = false">{{ L.switches.cancel }}</button>
      </template>
      <button v-else type="button" class="r-btn" data-sm :disabled="!sw.can('line-set') || sw.busy.value[line.line]" @click="toggleLine(!line.enabled)">{{ line.enabled ? RELEASE_LINE_META.cut : RELEASE_LINE_META.resume }}</button>
    </div>
    <ReleaseHead :release="release" :gate="gate" />
    <p v-if="release.live" class="r-cap">{{ R.live.readOnly }}</p>
    <div v-if="release.live && release.live.kind !== 'release'" class="r-empty">{{ R.live.lot }}</div>
    <div v-else-if="release.live && !release.live.detail" class="r-empty" :role="detailFailed ? 'alert' : 'status'">
      {{ detailFailed ? `${R.live.loadFailed} : ${detailFailed}` : R.live.loading }} <button v-if="detailFailed" type="button" class="r-btn" data-sm @click="rel.loadDetail(String(route.params.id))">{{ R.live.retry }}</button></div>
    <component :is="pane[gate]" v-else :release="release" />
    <div v-if="rel.simulated.value" class="r-row" role="group" aria-label="Démonstration">
      <button type="button" class="r-btn" data-sm @click="deliverAll(release.state)">{{ L.releases.demo.deliver }}</button>
      <button type="button" class="r-btn" data-sm @click="greenToMain(release.state)">{{ L.releases.demo.green }}</button>
      <button type="button" class="r-btn" data-sm @click="rel.reset()">{{ L.releases.demo.reset }}</button>
    </div>
  </template>
  <div v-else class="r-empty">{{ L.card.notFound }} · <NuxtLink to="/releases" class="r-link">{{ L.releases.listCrumb }}</NuxtLink></div>
</template>
