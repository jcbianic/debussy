<script setup lang="ts">
import { stacksFor } from "~/utils/boardModel";
import { needsHuman } from "~/utils/home";
import { hhmmLocal, readBanner } from "~/utils/cards";
import { boardContext } from "~/utils/newTask";
const route = useRoute();
const kind = String(route.params.kind) === "self" ? "self" : "production";
const { gw, snap, contexts, context: ctxFilter, columnsFor, waitingSelf, waitingProd, contextInfo, density, folded, hasThemes } = useConsole();
// Le contexte dans l'URL (`?context=tempo`, un lien de la section de la barre, MAPPING.md § 27) : le board de production s'ouvre filtré sur lui,
// dès que le snapshot le connaît, et à chaque lien suivi ; changé au sélecteur, l'URL le suit, un rechargement garde le même board.
const router = useRouter();
watch([() => route.query.context, contexts], ([q, list]) => {
  if (kind === "production" && typeof q === "string" && list.some((c) => c.id === q) && ctxFilter.value !== q) ctxFilter.value = q;
}, { immediate: true });
watch(ctxFilter, (c) => {
  if (kind === "production" && typeof route.query.context === "string" && route.query.context !== c) void router.replace({ query: { ...route.query, context: c } });
});
useSessions();
const { burn, isLive } = useBoardLive();
const waitingYou = computed(() => (kind === "self" ? waitingSelf.value : waitingProd.value));
const columns = computed(() => columnsFor(kind));
const brandName = computed(() => brandNameOf(gw.snapshot.value));
useHead({ title: computed(() => `${kind === "self" ? L.boards.self : L.boards.production} · ${brandName.value}`) });
// Le board de production prend la couleur de son contexte ; l'auto-amélioration garde celle de l'instance.
const accent = computed(() => (kind === "self" ? "var(--sk-accent)" : contextInfo.value && contextInfo.value.id !== "self" ? contextInfo.value.color : "var(--sk-ink3)"));
const scope = computed(() => (kind === "self" ? L.brand.selfScope(brandName.value) : contextInfo.value && contextInfo.value.id !== "self" ? L.sidebar.context_(contextInfo.value.label) : "Data et Tempo"));
// « Nouvelle tâche » de l'en-tête : la modale s'ouvre sur le contexte du board (utils/newTask.ts).
const { openNewTask } = useOverlays();
const addHere = () => openNewTask({ from: "board", context: boardContext(kind, ctxFilter.value) });
const filter = ref<"all" | "you" | "live">("all");
// Regroupement par sujet : les colonnes restent celles du board, chaque étape se range en groupes. Mémorisé.
const bySubject = usePref<boolean>("debussy-board-subjects", false);
const items = [
  { label: L.board.all, value: "all" },
  { label: L.board.mine, value: "you" },
  { label: L.board.live, value: "live" },
];
const visible = computed(() =>
  columns.value.map((col) => ({
    ...col,
    cards: col.cards.filter((c) =>
      filter.value === "all" ? true : filter.value === "you" ? needsHuman(c) : isLive(c.task),
    ),
  })),
);
// Colonnes empilées : plusieurs étapes dans une même colonne, pour donner de la largeur aux cartes. Même disposition pour les deux boards
// (DEFAULT_STACKS) ; seules les étapes changent (celles du workflow du contexte pour la production).
const stacks = computed(() => stacksFor(kind, columns.value.map((s) => s.id)).map((ids) => ids.map((id) => visible.value.find((c) => c.id === id)!).map((c) => ({ step: { id: c.id, label: c.label, hint: c.hint }, cards: c.cards }))));
const delivered = computed(() => snap.value?.stats?.delivered);
const medianMin = computed(() => (delivered.value?.medianMs == null ? null : delivered.value.medianMs / 60000));
// La cible est celle du cœur, jamais une valeur par défaut d'ici : sans `stats` il n'y a ni résumé ni retard.
const targetMin = computed(() => (snap.value?.stats ? snap.value.stats.targetDeliveryMs / 60000 : null));
const slow = computed(() => medianMin.value !== null && targetMin.value !== null && medianMin.value > targetMin.value);
const soon = computed(() => kind === "production" && !gw.has("production-board"));
// GitHub ne répond pas pour un contexte du board : un bandeau dit depuis quand les cartes sont celles affichées, et pourquoi.
const banners = computed(() => {
  if (kind !== "production") return [];
  const prod = contexts.value.filter((c) => c.id !== "self" && (!contextInfo.value || contextInfo.value.id === "self" || c.id === contextInfo.value.id));
  return prod.map((c) => readBanner(c.label, c.read, hhmmLocal)).filter((b) => b !== null);
});

</script>

<template>
  <ComingSoon v-if="soon" :title="L.boards.productionSoonTitle" :text="L.boards.productionSoon" />
  <div v-else class="page">
    <div class="bar" :style="{ '--kind': accent }">
      <div>
        <p class="kind"><UIcon :name="kind === 'self' ? 'i-lucide-infinity' : 'i-lucide-factory'" class="size-4" />{{ kind === "self" ? L.boards.self : L.boards.production }}<span>{{ scope }}</span></p>
        <h1>{{ kind === "self" ? L.boards.self : L.boards.production }}</h1>
        <p class="sum">
          <span v-if="medianMin !== null" class="num"><b :data-slow="slow || undefined">{{ fmtDuration(medianMin) }}</b> {{ L.board.medianDelay }} {{ targetMin === null ? "" : fmtDuration(targetMin) }}</span>
          <span v-if="delivered" class="num">{{ delivered.count }} {{ L.board.delivered(delivered.count) }} {{ L.board.onDays }} {{ snap?.stats?.windowDays }} {{ L.board.days }}</span>
          <span v-if="waitingYou" class="you num">{{ L.board.waitingYou(waitingYou) }}</span>
        </p>
      </div>
      <div class="actions">
        <UTooltip :text="L.board.groupBySubject"><UButton icon="i-lucide-layers" :label="L.board.bySubject" :variant="bySubject ? 'soft' : 'ghost'" color="neutral" :aria-pressed="bySubject" @click="bySubject = !bySubject" /></UTooltip>
        <div class="dens" role="group" :aria-label="L.board.density">
          <UTooltip :text="L.board.full"><button type="button" :aria-pressed="density === 'full'" :aria-label="L.board.full" @click="density = 'full'; folded = {}"><UIcon name="i-lucide-rows-3" class="size-4" /></button></UTooltip>
          <UTooltip :text="L.board.compact"><button type="button" :aria-pressed="density === 'compact'" :aria-label="L.board.compact" @click="density = 'compact'; folded = {}"><UIcon name="i-lucide-align-justify" class="size-4" /></button></UTooltip>
        </div>
        <UTabs v-model="filter" :items="items" :content="false" size="sm" variant="pill" color="neutral" class="w-auto" />
        <!-- Les entrées du contexte affiché (MAPPING.md § 28) : un contexte sans entrées ne montre rien. -->
        <ContextIntake v-if="kind === 'production' && contextInfo && contextInfo.id !== 'self'" :context="contextInfo.id" />
        <UButton icon="i-lucide-plus" :label="L.board.newTask" @click="addHere" />
      </div>
    </div>

    <BuildHalt />

    <p v-for="b in banners" :key="b.text" class="readbar" :data-tone="b.tone" role="status"><UIcon :name="b.tone === 'warn' ? 'i-lucide-cloud-off' : 'i-lucide-loader'" class="size-4" />{{ b.text }}</p>

    <div v-if="burn.sessions" class="burnbar" role="status">
      <span class="led" /><b class="num">{{ L.board.sessionsOnCards(burn.sessions, burn.cards)[0] }}</b> {{ L.board.sessionsOnCards(burn.sessions, burn.cards)[1] }} <b class="num">{{ L.board.sessionsOnCards(burn.sessions, burn.cards)[2] }}</b>
      <span v-if="burn.costUsd > 0" class="num">· {{ burn.costUsd.toFixed(2) }} $ {{ L.board.spent }}</span>
      <button type="button" class="lnk" @click="filter = filter === 'live' ? 'all' : 'live'">{{ filter === "live" ? L.board.showAll : L.board.onlyThose }}</button>
    </div>

    <div class="cols" role="region" :aria-label="L.board.columns" tabindex="0">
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
.actions { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.burnbar { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; padding: 8px 12px; border-radius: var(--sk-radius); background: color-mix(in oklab, var(--sk-ok) 12%, transparent); color: var(--sk-ink2); font-size: 13px; }
.burnbar b { color: var(--sk-ink); }
.burnbar .led { width: 7px; height: 7px; border-radius: 99px; background: var(--sk-ok); animation: breathe 2s ease-in-out infinite; }
.lnk { margin-left: auto; border: 0; background: none; color: var(--sk-accent); font: 600 12.5px var(--sk-font-ui); cursor: pointer; }
.readbar { display: flex; align-items: center; gap: 8px; margin: 0; padding: 8px 12px; border-radius: var(--sk-radius); background: color-mix(in oklab, var(--sk-warn) 14%, transparent); color: var(--sk-ink); font-size: 13px; }
.readbar[data-tone="info"] { background: var(--sk-sunk); color: var(--sk-ink2); }
.readbar[data-tone="warn"] > :first-child { flex: none; color: var(--sk-warn); }
@keyframes breathe { 50% { opacity: .35; } }
.cols { display: flex; gap: 12px; overflow-x: auto; padding-bottom: 12px; align-items: flex-start; }
html[data-skin="partition"] .cols { gap: 0; }
</style>
