<script setup lang="ts">
import { stacksOf } from "~/utils/boardModel";
import { needsHuman } from "~/utils/home";
const route = useRoute();
const kind = String(route.params.kind) === "self" ? "self" : "production";
const { gw, snap, steps, columnsFor, waitingSelf, waitingProd, contextInfo, density, folded, hasThemes } = useConsole();
useSessions();
const { burn, isLive } = useBoardLive();
const waitingYou = computed(() => (kind === "self" ? waitingSelf.value : waitingProd.value));
const columns = computed(() => columnsFor(kind));
useHead({ title: kind === "self" ? "Auto-amélioration · Debussy" : "Production · Debussy" });
// Le board de production prend la couleur de son contexte ; l'auto-amélioration garde celle de l'instance.
const accent = computed(() => (kind === "self" ? "var(--sk-accent)" : contextInfo.value && contextInfo.value.id !== "self" ? contextInfo.value.color : "var(--sk-ink3)"));
const scope = computed(() => (kind === "self" ? "Mauricio s'améliore lui-même" : contextInfo.value && contextInfo.value.id !== "self" ? `Contexte ${contextInfo.value.label}` : "Data et Tempo"));
const { newTask } = useOverlays();
const filter = ref<"all" | "you" | "live">("all");
// Regroupement par sujet : les colonnes restent celles du board, chaque étape se range en groupes. Mémorisé.
const bySubject = useCookie<boolean>("debussy-board-subjects", { default: () => false, maxAge: 60 * 60 * 24 * 365 });
const items = [
  { label: "Tout", value: "all" },
  { label: "À moi", value: "you" },
  { label: "En cours", value: "live" },
];
const visible = computed(() =>
  columns.value.map((col) => ({
    ...col,
    cards: col.cards.filter((c) =>
      filter.value === "all" ? true : filter.value === "you" ? needsHuman(c) : isLive(c.task),
    ),
  })),
);
// Colonnes empilées : plusieurs étapes dans une même colonne, pour donner de la largeur aux cartes.
const stacks = computed(() => stacksOf(steps.value.map((s) => s.id)).map((ids) => ids.map((id) => visible.value.find((c) => c.id === id)!).map((c) => ({ step: { id: c.id, label: c.label, hint: c.hint }, cards: c.cards }))));
const delivered = computed(() => snap.value?.stats?.delivered);
const medianMin = computed(() => (delivered.value?.medianMs == null ? null : Math.round((delivered.value.medianMs / 60000) * 10) / 10));
const targetMin = computed(() => Math.round((snap.value?.stats?.targetDeliveryMs ?? 900000) / 60000));
const slow = computed(() => medianMin.value !== null && medianMin.value > targetMin.value);
const soon = computed(() => kind === "production" && !gw.has("production-board"));

</script>

<template>
  <ComingSoon v-if="soon" title="Board de production" text="Les boards Data et Tempo arrivent avec les workflows de production du cœur. Pour l'instant, Debussy ne gère que l'auto-amélioration." />
  <div v-else class="page">
    <div class="bar" :style="{ '--kind': accent }">
      <div>
        <p class="kind"><UIcon :name="kind === 'self' ? 'i-lucide-infinity' : 'i-lucide-factory'" class="size-4" />{{ kind === "self" ? "Auto-amélioration" : "Production" }}<span>{{ scope }}</span></p>
        <h1>{{ kind === "self" ? "Auto-amélioration" : "Production" }}</h1>
        <p class="sum">
          <span v-if="medianMin !== null" class="num"><b :data-slow="slow || undefined">{{ medianMin }} min</b> de délai médian · cible {{ targetMin }}</span>
          <span v-if="delivered" class="num">{{ delivered.count }} {{ delivered.count > 1 ? 'livrées' : 'livrée' }} sur {{ snap?.stats?.windowDays }} j</span>
          <span v-if="waitingYou" class="you num">{{ waitingYou }} attendent ton verdict ou ta réponse</span>
        </p>
      </div>
      <div class="actions">
        <UTooltip text="Regrouper les cartes par sujet dans chaque colonne"><UButton icon="i-lucide-layers" label="Par sujet" :variant="bySubject ? 'soft' : 'ghost'" color="neutral" :aria-pressed="bySubject" @click="bySubject = !bySubject" /></UTooltip>
        <div class="dens" role="group" aria-label="Densité des cartes">
          <UTooltip text="Cartes détaillées"><button type="button" :aria-pressed="density === 'full'" aria-label="Cartes détaillées" @click="density = 'full'; folded = {}"><UIcon name="i-lucide-rows-3" class="size-4" /></button></UTooltip>
          <UTooltip text="Cartes repliées"><button type="button" :aria-pressed="density === 'compact'" aria-label="Cartes repliées" @click="density = 'compact'; folded = {}"><UIcon name="i-lucide-align-justify" class="size-4" /></button></UTooltip>
        </div>
        <UTabs v-model="filter" :items="items" :content="false" size="sm" variant="pill" color="neutral" class="w-auto" />
        <UButton icon="i-lucide-plus" label="Nouvelle tâche" @click="newTask = true" />
      </div>
    </div>

    <div v-if="burn.sessions" class="burnbar" role="status">
      <span class="led" /><b class="num">{{ burn.sessions }} session{{ burn.sessions > 1 ? "s" : "" }}</b> en cours sur <b class="num">{{ burn.cards }} carte{{ burn.cards > 1 ? "s" : "" }}</b>
      <span v-if="burn.costUsd > 0" class="num">· {{ burn.costUsd.toFixed(2) }} $ dépensés</span>
      <button type="button" class="lnk" @click="filter = filter === 'live' ? 'all' : 'live'">{{ filter === "live" ? "Tout afficher" : "Ne voir que celles-là" }}</button>
    </div>

    <div class="cols" role="region" aria-label="Colonnes du board" tabindex="0">
      <BoardColumn v-for="st in stacks" :key="st[0]!.step.id" :sections="st" :by-subject="bySubject" />
    </div>

  </div>
</template>

<style scoped>
.page { padding: 20px 24px 40px; display: flex; flex-direction: column; gap: 20px; }
.kind { display: inline-flex; align-items: center; gap: 8px; margin: 0 0 8px; padding: 3px 10px 3px 8px; border-radius: 99px; background: color-mix(in oklab, var(--kind) 14%, transparent); color: var(--kind); font: 600 11px/18px var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; }
.kind span { font-weight: 400; color: var(--sk-ink2); letter-spacing: .02em; text-transform: none; }
.bar { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; flex-wrap: wrap; }
h1 { margin: 0; font: var(--sk-title-weight) 26px/1.1 var(--sk-font-display); letter-spacing: var(--sk-title-tracking); }
.sum { display: flex; flex-wrap: wrap; gap: 4px 16px; margin: 8px 0 0; font-size: 13px; color: var(--sk-ink2); }
.sum b { color: var(--sk-ink); }
.sum b[data-slow] { color: var(--sk-warn); }
.you { color: var(--sk-human); font-weight: 600; }
.dens { display: inline-flex; padding: 2px; border-radius: var(--sk-radius); background: var(--sk-sunk); }
.dens button { display: grid; place-items: center; width: 30px; height: 28px; border: 0; border-radius: calc(var(--sk-radius) - 1px); background: none; color: var(--sk-ink2); cursor: pointer; }
.dens button[aria-pressed="true"] { background: var(--sk-raised); color: var(--sk-ink); box-shadow: 0 1px 2px rgb(0 0 0 / .15); }
.actions { display: flex; align-items: center; gap: 10px; }
.burnbar { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; padding: 8px 12px; border-radius: var(--sk-radius); background: color-mix(in oklab, var(--sk-ok) 12%, transparent); color: var(--sk-ink2); font-size: 13px; }
.burnbar b { color: var(--sk-ink); }
.burnbar .led { width: 7px; height: 7px; border-radius: 99px; background: var(--sk-ok); animation: breathe 2s ease-in-out infinite; }
.lnk { margin-left: auto; border: 0; background: none; color: var(--sk-accent); font: 600 12.5px var(--sk-font-ui); cursor: pointer; }
@keyframes breathe { 50% { opacity: .35; } }
.cols { display: flex; gap: 12px; overflow-x: auto; padding-bottom: 12px; align-items: flex-start; }
html[data-skin="partition"] .cols { gap: 0; }
</style>
