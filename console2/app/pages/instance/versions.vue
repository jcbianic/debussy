<script setup lang="ts">
useHead({ title: "Versions · Debussy" });
const { public: pub } = useRuntimeConfig();
import { releases } from "~/data/mock";
const { system, updating, update } = useConsole();
const toast = useToast();
const comps = computed(() => system.value.versions);
async function run(name: string) {
  const r = await update("core");
  toast.add(r.ok ? { title: `Mise à jour de ${name}`, description: "La nouvelle version est construite à côté ; le cœur et la console basculent quand elle est prête.", icon: "i-lucide-download", color: "info" } : { title: "Mise à jour impossible", description: r.error.message, icon: "i-lucide-triangle-alert", color: "warning" });
}
type Bg = { active: { release: string; port: number } | null; candidate?: { release: string; ready: boolean; status: string; step?: string; error?: string } | null; swap?: { release: string } | null; history?: { release: string; at: string; state: string; note?: string }[] };
const bg = ref<Bg | null>(null);
async function poll() { try { bg.value = await $fetch<Bg>("/__bg/state", { retry: 0 }); } catch { bg.value = null; } }
usePoll(poll, 2000);
const stateLabel = { active: "Sert le trafic", standby: "En attente (retour arrière)", building: "Build en cours", failed: "Échec", "rolled-back": "Bascule annulée" } as const;
const STEP = { checkout: "récupération du code", "core-deps": "dépendances du cœur", "console-install": "dépendances de la console", "console-build": "build de la console", verify: "vérification à blanc", swap: "bascule" } as Record<string, string>;
</script>

<template>
  <div class="page">
    <header class="bar">
      <h1>Versions et déploiement</h1>
      <p>Le cœur et la console d'une version se construisent ensemble, à côté de ceux qui servent. Le trafic ne bascule qu'une fois la version vérifiée ; si la bascule échoue, la précédente reprend.</p>
    </header>

    <section aria-labelledby="comp">
      <h2 id="comp" class="h2">Composants</h2>
      <ul class="comps" role="list">
        <li v-for="c in comps" :key="c.key" :data-drift="c.behind === true || undefined">
          <div class="cn"><b>{{ c.name }}</b></div>
          <div class="cv"><span class="mono">{{ updating[c.key] ? "mise à jour…" : c.running }}</span><small v-if="c.behind === true && !updating[c.key]">nouvelle version : <span class="mono">{{ c.latest }}</span></small><small v-else-if="c.behind === 'unknown'">version amont inconnue</small><small v-else-if="!updating[c.key]">à jour avec l'amont</small></div>
          <UButton v-if="c.behind === true" :loading="updating[c.key]" label="Mettre à jour" icon="i-lucide-download" color="warning" variant="soft" @click="run(c.name)" />
          <UBadge v-else label="À jour" color="success" variant="subtle" icon="i-lucide-check" />
        </li>
      </ul>
      <p class="expl">La nouvelle version se prépare toute seule dès qu'elle paraît sur la branche suivie. Le clic ne fait que basculer : le cœur finit ses atterrissages, le suivant reprend les sessions depuis le journal, et la console bascule quand elle est saine contre lui.</p>
    </section>

    <h2 class="h2">Releases</h2>
    <UAlert v-if="!bg" icon="i-lucide-plug-zap" color="neutral" variant="subtle" title="Superviseur absent" description="Lancez le cœur et la console par « npm run supervise » pour voir l'état réel des versions. Les lignes ci-dessous sont simulées." />
    <UAlert v-else-if="bg.swap" icon="i-lucide-arrow-left-right" color="info" variant="subtle" :title="`Bascule vers ${bg.swap.release}`" description="Les requêtes attendent quelques secondes le nouveau cœur ; rien n'est refusé." />
    <UAlert v-else-if="bg.candidate && bg.candidate.status === 'failed'" icon="i-lucide-triangle-alert" color="warning" variant="subtle" :title="`La version ${bg.candidate.release} n'a pas pu être préparée (${STEP[bg.candidate.step ?? ''] ?? bg.candidate.step ?? 'étape inconnue'})`" :description="bg.candidate.error" />
    <UAlert v-else-if="bg.candidate && bg.candidate.ready" icon="i-lucide-check-circle" color="success" variant="subtle" :title="`La version ${bg.candidate.release} est prête`" description="Construite et vérifiée à côté : « Mettre à jour » bascule sans attendre." />
    <UAlert v-else-if="bg.candidate" icon="i-lucide-loader-circle" color="info" variant="subtle" :title="`Version ${bg.candidate.release} en préparation : ${STEP[bg.candidate.step ?? ''] ?? bg.candidate.step ?? '…'}`" description="La version active continue de servir pendant ce temps." />

    <ol class="rel" role="list">
      <li v-for="r in (bg?.history ?? []).length ? bg!.history!.map((h) => ({ id: h.release, at: h.at, state: h.state, commit: '', note: '' })) : releases" :key="r.id" :data-state="r.state">
        <span class="dot" />
        <span class="id mono">{{ r.id }}<em v-if="r.id === pub.buildId"> · cette page</em></span>
        <span class="st">{{ stateLabel[r.state as keyof typeof stateLabel] ?? r.state }}</span>
        <span class="note">{{ r.note }} <code v-if="r.commit" class="mono">{{ r.commit }}</code></span>
        <span class="at num">{{ r.at }}</span>
      </li>
    </ol>
  </div>
</template>

<style scoped>
.page { padding: 20px 28px 48px; display: flex; flex-direction: column; gap: 16px; }
h1 { margin: 0; font: var(--sk-title-weight) 26px/1.1 var(--sk-font-display); }
.bar p { margin: 8px 0 0; max-width: 62ch; font-size: 14px; color: var(--sk-ink2); }
.rel { list-style: none; margin: 8px 0 0; padding: 0; border-top: 1px solid var(--sk-line); }
.rel li { display: grid; grid-template-columns: 14px 230px 200px 1fr 110px; align-items: center; gap: 14px; padding: 13px 4px; border-bottom: 1px solid var(--sk-line); font-size: 13.5px; }
.dot { width: 9px; height: 9px; border-radius: 99px; background: var(--sk-line2); }
li[data-state="active"] .dot { background: var(--sk-ok); box-shadow: 0 0 0 4px color-mix(in oklab, var(--sk-ok) 22%, transparent); }
li[data-state="building"] .dot { background: var(--sk-info); animation: b 1.2s infinite; } @keyframes b { 50% { opacity: .3; } }
li[data-state="failed"] .dot { background: var(--sk-bad); }
.id { font-size: 12.5px; } .id em { font-style: normal; color: var(--sk-accent); }
.note code { margin-left: 6px; color: var(--sk-ink3); font-size: 12px; } .at { text-align: right; color: var(--sk-ink3); }
@media (max-width: 900px) { .rel li { grid-template-columns: 14px 1fr; } .note, .at, .st { grid-column: 2; } }
.h2 { margin: 8px 0 0; font: 600 12px/1 var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink2); }
.comps { list-style: none; margin: 12px 0 0; padding: 0; border-top: 1px solid var(--sk-line); }
.comps li { display: grid; grid-template-columns: 220px 1fr auto; align-items: center; gap: 20px; padding: 14px 4px; border-bottom: 1px solid var(--sk-line); }
.cn { display: flex; flex-direction: column; } .cn .mono { font-size: 12px; color: var(--sk-ink3); }
.cv { display: flex; flex-direction: column; gap: 2px; } .cv small { font-size: 12.5px; color: var(--sk-ink3); } li[data-drift] .cv small { color: var(--sk-warn); font-weight: 600; }
.expl { margin: 10px 0 0; font-size: 13px; color: var(--sk-ink3); max-width: 80ch; }
</style>
