<script setup lang="ts">
useHead({ title: "Panneau de contrôle · Debussy" });
// Cinq pages sous un même en-tête : « Temps réel » (piloter), « Coûts & modèles » et « Échecs » (comprendre et régler), « Supervision » et
// « Incidents » (les superviseurs des cartes orchestrées, SUP-12). La période et le regroupement sont partagés ; seuls les écrans qui les
// utilisent les affichent. Le bandeau « supervision en panne » tient sur toutes (il relit /api/supervision toutes les 30 s).
const route = useRoute();
const { gw, contextInfo, period } = useControl();
const pages = [
  { to: "/control", label: "Temps réel", icon: "i-lucide-activity" },
  { to: "/control/couts", label: "Coûts & modèles", icon: "i-lucide-coins" },
  { to: "/control/echecs", label: "Échecs", icon: "i-lucide-triangle-alert" },
  { to: "/control/supervision", label: "Supervision", icon: "i-lucide-shield-check" },
  { to: "/control/incidents", label: "Incidents", icon: "i-lucide-siren" },
];
const here = computed(() => {
  for (const p of ["couts", "echecs", "supervision", "incidents"] as const) if (route.path.startsWith(`/control/${p}`)) return p;
  return "now";
});
const periodOptions = [{ value: 7, label: "7 jours" }, { value: 30, label: "30 jours" }, { value: 90, label: "90 jours" }];
const simulated = computed(() => !gw.live.value);
</script>

<template>
  <div class="page">
    <header class="bar">
      <div class="ttl">
        <h1>Panneau de contrôle</h1>
        <span v-if="simulated" class="sim" title="Le cœur n'est pas branché : les chiffres sont simulés.">données simulées</span>
      </div>
      <div class="tools">
        <ControlSeg v-if="here === 'couts' || here === 'echecs'" v-model="period" :options="periodOptions" aria="Période" />
        <ControlGroupBy v-if="simulated && here === 'now'" />
      </div>
    </header>
    <nav class="tabs" aria-label="Pages du panneau de contrôle">
      <NuxtLink v-for="p in pages" :key="p.to" :to="p.to" class="tab" :aria-current="(p.to === '/control' ? here === 'now' : route.path.startsWith(p.to)) ? 'page' : undefined"><UIcon :name="p.icon" class="size-4" />{{ p.label }}</NuxtLink>
    </nav>
    <ControlSupervisionBanner />
    <p v-if="contextInfo && simulated && here === 'now'" class="note">Le filtre de contexte ({{ contextInfo.label }}) s'applique à la liste des sessions et à « À traiter » ; la machine, le cloud et le quota servent tous les contextes.</p>
    <p v-else-if="contextInfo && simulated && (here === 'couts' || here === 'echecs')" class="note">L'historique est celui du compte : il ne suit pas le filtre de contexte ({{ contextInfo.label }}).</p>
    <NuxtPage />
    <ChartTip />
  </div>
</template>

<style scoped>
.page { padding: 20px 28px 48px; display: flex; flex-direction: column; gap: 16px; }
.bar { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px 20px; }
.ttl { display: flex; align-items: baseline; gap: 12px; }
h1 { margin: 0; font: var(--sk-title-weight) 26px/1.1 var(--sk-font-display); }
.sim { padding: 1px 8px; border: 1px dashed var(--sk-line2); border-radius: 4px; font: 500 11px var(--sk-font-mono); color: var(--sk-ink3); }
.tools { display: flex; flex-wrap: wrap; gap: 10px; }
.tabs { display: flex; flex-wrap: wrap; gap: 4px; border-bottom: 1px solid var(--sk-line); }
.tab { display: inline-flex; align-items: center; gap: 7px; padding: 9px 14px; margin-bottom: -1px; border-bottom: 2px solid transparent; color: var(--sk-ink2); font: 500 13.5px var(--sk-font-ui); text-decoration: none; }
.tab:hover { color: var(--sk-ink); }
.tab[aria-current="page"] { color: var(--sk-ink); font-weight: 600; border-bottom-color: var(--sk-accent); }
.note { margin: 0; font-size: 12.5px; color: var(--sk-ink3); }
@media (max-width: 600px) { .page { padding: 16px 16px 40px; } }
</style>
