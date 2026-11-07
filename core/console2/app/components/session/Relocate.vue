<script setup lang="ts">
// Déplacer une session de build en cours (ADR 0010) : local ↔ cloud. Le geste montre d'abord un aperçu tiré de /api/host
// (machine, emplacements) et de l'usage déjà mesuré ; rien ne part avant la confirmation.
import type { SessionView } from "@contract";

const props = defineProps<{ session: SessionView }>();
const { gw } = useConsole();
const { sample, error, refresh } = useHost();
const toast = useToast();
const open = ref(false);
const bus = useCommand("relocate");
const busy = computed(() => bus.state.busy.value.relocate === true);

const to = computed(() => (props.session.where === "cloud" ? "local" : "cloud"));
const offered = computed(() => gw.live.value && gw.can("relocate") && props.session.state === "running" && props.session.role === "build");
const slots = computed(() => sample.value?.sessions);
// La machine ne mesure pas chaque session : sa charge est répartie à parts égales entre les sessions locales ouvertes (estimation).
const share = computed(() => {
  const h = sample.value;
  if (!h || !slots.value) return undefined;
  const n = Math.max(1, slots.value.running);
  return { cpu: Math.round(h.cpu.percent / n), mem: Math.round((h.mem.usedGb / n) * 10) / 10 };
});

async function go() {
  if (busy.value) return;
  const receipt = await bus.run("relocate", { session: props.session.id, to: to.value }, { exclusive: true });
  if (!receipt?.ok) {
    toast.add({ title: "Le cœur n'a pas déplacé la session", description: receipt?.ok === false ? receipt.error.message : "", icon: "i-lucide-triangle-alert", color: "warning" });
    return;
  }
  open.value = false;
  toast.add({ title: `Session déplacée vers ${to.value === "cloud" ? "le cloud" : "la machine"}`, description: "Sa branche est poussée, elle reprend de l'autre côté.", icon: "i-lucide-check", color: "success" });
  // L'arrêt et la reprise sont asynchrones : on relit les emplacements tant que le cœur n'a pas fini.
  for (const delay of [800, 3000, 8000]) setTimeout(refresh, delay);
}
</script>

<template>
  <span v-if="offered" class="relocate">
    <UButton :icon="to === 'cloud' ? 'i-lucide-cloud-upload' : 'i-lucide-cloud-download'" size="xs" color="neutral" variant="outline" :label="to === 'cloud' ? 'Vers le cloud' : 'Rapatrier'" :aria-expanded="open" @click.prevent.stop="open = !open" />
    <div v-if="open" class="preview" role="group" :aria-label="`Aperçu du déplacement de ${session.id}`" @click.prevent.stop>
      <p class="lead"><b>{{ session.where === "cloud" ? "cloud → local" : "local → cloud" }}</b> · la branche est poussée, la session s'arrête puis reprend de l'autre côté sans perdre un commit.</p>
      <dl>
        <div v-if="sample && share"><dt>Machine</dt><dd class="num">CPU {{ sample.cpu.percent }} % · mémoire {{ sample.mem.usedGb }} / {{ sample.mem.totalGb }} Go<template v-if="session.where === 'local'"> · cette session ≈ {{ share.cpu }} % et {{ share.mem }} Go (estimation)</template></dd></div>
        <div v-else><dt>Machine</dt><dd class="muted">{{ error ?? "échantillon en cours de lecture…" }}</dd></div>
        <div v-if="slots && session.where === 'local'"><dt>Emplacement local</dt><dd class="num">libéré : {{ slots.running }} → {{ Math.max(0, slots.running - 1) }} sur {{ slots.max }}</dd></div>
        <div v-else-if="slots"><dt>Emplacement local</dt><dd class="num">pris : {{ slots.running }} → {{ slots.running + 1 }} sur {{ slots.max }}<template v-if="slots.running >= slots.max"> (aucun libre : la session attendra en file)</template></dd></div>
        <div v-if="slots?.cloud"><dt>Pool cloud</dt><dd class="num">{{ slots.cloud.running }} / {{ slots.cloud.max }} <template v-if="session.where === 'local'">→ {{ slots.cloud.running + 1 }}</template></dd></div>
        <div><dt>Coût</dt><dd class="num">{{ session.usage ? `${fmtCost(session.usage.costUsd)} déjà dépensés` : "aucun usage mesuré" }}<template v-if="session.where === 'local'"> · le cloud facture la suite à l'abonnement ; le cœur ne déclare pas de budget cloud</template></dd></div>
      </dl>
      <div class="act">
        <UButton size="xs" color="neutral" variant="ghost" label="Annuler" @click="open = false" />
        <UButton size="xs" :loading="busy" icon="i-lucide-send" :label="`Déplacer vers ${to === 'cloud' ? 'le cloud' : 'la machine'}`" @click="go" />
      </div>
    </div>
  </span>
</template>

<style scoped>
.relocate { position: relative; display: inline-flex; }
.preview { position: absolute; z-index: 20; top: calc(100% + 6px); right: 0; width: min(440px, 80vw); padding: 12px 14px; background: var(--sk-surface); border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); box-shadow: 0 18px 40px -20px rgb(0 0 0 / .45); text-align: left; font-size: 12.5px; }
.lead { margin: 0 0 8px; color: var(--sk-ink2); }
dl { margin: 0; display: grid; gap: 6px; }
dl > div { display: grid; grid-template-columns: 110px 1fr; gap: 8px; }
dt { color: var(--sk-ink3); }
dd { margin: 0; overflow-wrap: anywhere; }
.muted { color: var(--sk-ink3); }
.act { display: flex; justify-content: flex-end; gap: 6px; margin-top: 10px; }
</style>
