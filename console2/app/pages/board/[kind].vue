<script setup lang="ts">
import { stacksFor } from "~/utils/boardModel";
import { needsHuman } from "~/utils/home";
import { overdueBanner } from "~/utils/waiting";
import { hhmmLocal, readBanner } from "~/utils/cards";
import { boardContext } from "~/utils/newTask";
import { custody, filterBoard } from "~/utils/supervisionBoard";
import type { BoardWhereView, ProductionContextView } from "../../../contract-guildery/production";
const route = useRoute();
const kind = String(route.params.kind) === "self" ? "self" : "production";
const { gw, snap, contexts, context: ctxFilter, columnsFor, waitingSelf, waitingProd, contextInfo, density, folded, hasThemes, mailLive } = useConsole();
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
// « Discuter » (proposition 2026-11-04-d24) : le dock limité aux discussions de ce board, et « Nouvelle discussion » avec AIOps. Auto-amélioration
// seulement, sur un cœur qui sert le courrier ; le board de production aura les siennes (carte suivante).
const dock = useChatDock();
const canTalk = computed(() => kind === "self" && mailLive.value);
// Les superviseurs (SUP-16) : le bandeau sous l'en-tête, la sélection dans l'URL (?sup, ?tab, ?gray). La vue de la supervision est
// relue toutes les 30 s par ce board seul (le bandeau « en panne » lit la même, sans relire).
const sup = useSupervision({ poll: kind === "self" });
const { sel, pick, gray, tab } = useBoardSelection();
const waits = computed(() => new Set(columns.value.flatMap((c) => c.cards).filter((c) => c.waitingDirector).map((c) => c.task)));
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
// Le filtre d'un superviseur (SUP-16) : ses seules cartes (« Masquer les autres ») ou les autres grisées ; le Board Master : aucun filtre.
const filtered = computed(() => filterBoard(visible.value, kind === "self" && sel.value.sup ? custody(sup.view.value, sel.value.sup) : null, sel.value.gray ? "dim" : "hide"));
const stacks = computed(() => stacksFor(kind, columns.value.map((s) => s.id)).map((ids) => ids.map((id) => filtered.value.columns.find((c) => c.id === id)!).map((c) => ({ step: { id: c.id, label: c.label, hint: c.hint }, cards: c.cards, collapsed: c.collapsed }))));
const delivered = computed(() => snap.value?.stats?.delivered);
const medianMin = computed(() => (delivered.value?.medianMs == null ? null : delivered.value.medianMs / 60000));
// La cible est celle du cœur, jamais une valeur par défaut d'ici : sans `stats` il n'y a ni résumé ni retard.
const targetMin = computed(() => (snap.value?.stats ? snap.value.stats.targetDeliveryMs / 60000 : null));
const slow = computed(() => medianMin.value !== null && targetMin.value !== null && medianMin.value > targetMin.value);
const soon = computed(() => kind === "production" && !gw.has("production-board"));
// GitHub ne répond pas pour un contexte du board : un bandeau dit depuis quand les cartes sont celles affichées, et pourquoi.
// Le mode d'exécution du board (proposition 2026-11-04-d16) : où part un Go. Servi pour Auto-amélioration seulement (`where` du contexte
// « self ») ; sans lui, pas de sélecteur. Les deux valeurs « Les deux » portent leur défaut : là où part « Go », l'autre lieu a son bouton.
const toast = useToast();
const where = computed(() => (kind === "self" ? ((snap.value?.contexts ?? []) as ProductionContextView[]).find((c) => c.id === "self")?.where : undefined));
const MODES = [
  { value: "local", label: "Local seulement", icon: "i-lucide-laptop", mode: "local", default: "local" },
  { value: "both-local", label: "Les deux · défaut local", icon: "i-lucide-split", mode: "both", default: "local" },
  { value: "both-cloud", label: "Les deux · défaut cloud", icon: "i-lucide-split", mode: "both", default: "cloud" },
  { value: "cloud", label: "Cloud seulement", icon: "i-lucide-cloud", mode: "cloud", default: "cloud" },
] as const;
type ModeValue = (typeof MODES)[number]["value"];
const modeValue = (w: BoardWhereView): ModeValue => (w.mode === "both" ? `both-${w.default}` : w.mode);
const modeBusy = ref(false);
const mode = computed<ModeValue | undefined>({
  get: () => (where.value ? modeValue(where.value) : undefined),
  set: async (value: ModeValue | undefined) => {
    const m = MODES.find((x) => x.value === value);
    if (!m || modeBusy.value || value === mode.value) return;
    modeBusy.value = true;
    const receipt = await gw.send({ kind: "board-mode", context: "self", mode: m.mode, ...(m.mode === "both" ? { default: m.default } : {}) });
    modeBusy.value = false;
    if (!receipt.ok) toast.add({ title: "Mode non changé", description: receipt.error.message, color: "error", icon: "i-lucide-circle-alert" });
    else toast.add({ title: `Mode du board : ${m.label}`, description: m.mode === "both" ? `Go part en ${m.default}, l'autre lieu a son bouton sur la carte.` : `Chaque Go part en ${m.mode}.`, color: "success", icon: m.icon });
  },
});
const modeIcon = computed(() => MODES.find((x) => x.value === mode.value)?.icon ?? "i-lucide-laptop");
// Le mode des cartes du board (lot 5 des cartes orchestrées) : comment naissent ses nouvelles cartes, classique (AIOps cadre, le maestro
// construit) ou orchestrée (une session par carte, du cadrage à la livraison). Servi pour Auto-amélioration et pour un contexte câblé (`cards` du
// contexte du board) ; sans lui, pas de sélecteur. Les cartes déjà déposées gardent leur mode.
// Le board de production filtré sur un contexte câblé (Inklyne) a le sien : `cards` de ce contexte ; non filtré, pas de sélecteur.
const cardsContext = computed(() => boardContext(kind, ctxFilter.value));
const cardMode = computed(() => ((snap.value?.contexts ?? []) as ProductionContextView[]).find((c) => c.id === cardsContext.value)?.cards);
const CARD_MODES = [
  { value: "classic", label: "Classique", icon: "i-lucide-user-round" },
  { value: "orchestrated", label: "Orchestrée", icon: "i-lucide-workflow" },
] as const;
type CardModeValue = (typeof CARD_MODES)[number]["value"];
const cardsBusy = ref(false);
const cards = computed<CardModeValue | undefined>({
  get: () => cardMode.value,
  set: async (value: CardModeValue | undefined) => {
    const m = CARD_MODES.find((x) => x.value === value);
    if (!m || cardsBusy.value || value === cards.value) return;
    cardsBusy.value = true;
    const receipt = await gw.send({ kind: "board-cards", context: cardsContext.value ?? "self", cards: m.value });
    cardsBusy.value = false;
    if (!receipt.ok) toast.add({ title: "Mode des cartes non changé", description: receipt.error.message, color: "error", icon: "i-lucide-circle-alert" });
    else toast.add({ title: `Mode des cartes : ${m.label}`, description: "Les nouvelles cartes naissent ainsi ; celles déjà déposées gardent leur mode.", color: "success", icon: m.icon });
  },
});
const cardsIcon = computed(() => CARD_MODES.find((x) => x.value === cards.value)?.icon ?? "i-lucide-user-round");
// Les cartes qui t'attendent alors que tu es là (SUP-5, `waitingDirector.overdue`) : un bandeau, qui ne fait que mener à la plus ancienne.
const nowMs = useState<number>("now", () => Date.now());
const overdue = computed(() => overdueBanner(columns.value.flatMap((c) => c.cards), nowMs.value));

// Le Mode présence (`focus` du contexte « self », patch local n° 17) : allumé, les Go attendent (cadrage et validations passent, les chantiers
// déjà Go finissent) ; `held` compte les Go en réserve. Sans `focus` servi, pas d'interrupteur.
const selfContext = computed(() => (kind === "self" ? ((snap.value?.contexts ?? []) as ProductionContextView[]).find((c) => c.id === "self") : undefined));
const focusMode = computed(() => selfContext.value?.focus);
const held = computed(() => selfContext.value?.held ?? 0);
const focusBusy = ref(false);
const focus = computed<boolean | undefined>({
  get: () => focusMode.value,
  set: async (value: boolean | undefined) => {
    if (value === undefined || focusBusy.value || value === focus.value) return;
    const releasing = held.value;
    focusBusy.value = true;
    const receipt = await gw.send({ kind: "board-focus", context: "self", focus: value });
    focusBusy.value = false;
    if (!receipt.ok) toast.add({ title: "Mode présence non changé", description: receipt.error.message, color: "error", icon: "i-lucide-circle-alert" });
    else if (value) toast.add({ title: "Mode présence activé", description: "Les Go attendent la nuit ; le cadrage et les validations passent, les chantiers déjà Go finissent.", color: "success", icon: "i-lucide-eye" });
    else toast.add({ title: "Mode présence désactivé", description: releasing ? `${releasing} Go partent.` : "Les Go partent à mesure qu'ils sont donnés.", color: "success", icon: "i-lucide-eye-off" });
  },
});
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
        <!-- Où partent les Go de ce board (MAPPING.md § 10) : local, cloud, ou les deux avec un défaut. -->
        <UTooltip v-if="where" text="Où partent les sessions des Go de ce board : sur la machine, dans le cloud de Claude Code, ou les deux (Go part au défaut, la carte offre l'autre lieu)">
          <USelect v-model="mode" :items="[...MODES]" value-key="value" :icon="modeIcon" :loading="modeBusy" :disabled="modeBusy" size="md" color="neutral" variant="outline" class="where" :ui="{ content: 'min-w-60' }" aria-label="Mode d'exécution du board" />
        </UTooltip>
        <!-- Comment naissent les nouvelles cartes de ce board : classique ou orchestrée. -->
        <UTooltip v-if="cardMode" text="Comment naissent les cartes déposées ici : classique (AIOps cadre, le maestro construit) ou orchestrée (une session par carte pilote du cadrage à la livraison). Les cartes déjà déposées gardent leur mode.">
          <div class="cardmode"><span class="cap" aria-hidden="true">Mode des cartes</span>
            <USelect v-model="cards" :items="[...CARD_MODES]" value-key="value" :icon="cardsIcon" :loading="cardsBusy" :disabled="cardsBusy" size="md" color="neutral" variant="outline" class="cards" aria-label="Mode des cartes du board" /></div>
        </UTooltip>
        <!-- Le Mode présence : les Go attendent (self seulement). -->
        <UTooltip v-if="focusMode !== undefined" text="Mode présence : un Go pas encore transmis reste en réserve (ni lancé ni repris) tant que le mode est allumé. Le cadrage, les questions et les validations passent, et les chantiers déjà Go finissent. Les Go partent à l'extinction.">
          <div class="cardmode"><USwitch v-model="focus" :loading="focusBusy" :disabled="focusBusy" label="Mode présence" aria-label="Mode présence du board" />
            <span v-if="focus && held" class="cap">{{ held }} Go en réserve</span></div>
        </UTooltip>
        <!-- Les entrées du contexte affiché (MAPPING.md § 28) : un contexte sans entrées ne montre rien. -->
        <ContextIntake v-if="kind === 'production' && contextInfo && contextInfo.id !== 'self'" :context="contextInfo.id" />
        <!-- Les fichiers qui définissent le board, en lecture seule : le bouton n'apparaît que si le cœur les sert (board Auto-amélioration). -->
        <BoardDefinition v-if="kind === 'self'" kind="self" :can-talk="canTalk" />
        <UTooltip v-if="canTalk" text="Les discussions ouvertes depuis ce board, et une nouvelle avec AIOps, l'état du board joint"><UButton icon="i-lucide-messages-square" label="Discuter" color="neutral" variant="outline" :aria-pressed="dock.open.value && dock.scope.value === 'board-self-'" @click="dock.showBoard('self')" /></UTooltip>
        <UButton icon="i-lucide-plus" :label="L.board.newTask" @click="addHere" />
      </div>
    </div>

    <BuildSwitch />
    <PoolSetting v-if="kind === 'self'" gauge />

    <BoardSupervisors v-if="kind === 'self'" :view="sup.view.value" :waits="waits" :now="sup.now.value" :selected="sel.sup" @select="pick" />

    <p v-if="overdue" class="readbar overdue" data-tone="warn" role="status"><UIcon name="i-lucide-hourglass" class="size-4" />{{ overdue.text }}<NuxtLink class="lnk" :to="`/board/tasks/${overdue.first.task}`">{{ L.waiting.open }}</NuxtLink></p>
    <!-- Un superviseur en panne (SUP-12) : le bandeau relit /api/supervision toutes les 30 s, et mène au panneau Supervision. -->
    <ControlSupervisionBanner v-if="kind === 'self'" link :poll="false" />
    <p v-for="b in banners" :key="b.text" class="readbar" :data-tone="b.tone" role="status"><UIcon :name="b.tone === 'warn' ? 'i-lucide-cloud-off' : 'i-lucide-loader'" class="size-4" />{{ b.text }}</p>

    <div v-if="burn.sessions" class="burnbar" role="status">
      <span class="led" /><b class="num">{{ L.board.sessionsOnCards(burn.sessions, burn.cards)[0] }}</b> {{ L.board.sessionsOnCards(burn.sessions, burn.cards)[1] }} <b class="num">{{ L.board.sessionsOnCards(burn.sessions, burn.cards)[2] }}</b>
      <span v-if="burn.costUsd > 0" class="num">· {{ burn.costUsd.toFixed(2) }} $ {{ L.board.spent }}</span>
      <button type="button" class="lnk" @click="filter = filter === 'live' ? 'all' : 'live'">{{ filter === "live" ? L.board.showAll : L.board.onlyThose }}</button>
    </div>

    <SupervisorPanel v-if="kind === 'self' && sel.sup && sel.sup !== 'boardmaster' && sup.view.value" :view="sup.view.value" :id="sel.sup" :tab="sel.tab" :now="sup.now.value" @tab="tab" @clear="pick(null)" />

    <SupervisorBoardMaster v-if="kind === 'self' && sel.sup === 'boardmaster' && sup.view.value" :view="sup.view.value" :tab="sel.tab" :now="sup.now.value" @tab="tab" @clear="pick(null)" />

    <BoardSupervisorFilter v-if="kind === 'self' && sel.sup" :sup="sel.sup" :summary="filtered.summary" :gray="sel.gray" @clear="pick(null)" @gray="gray" />

    <div class="cols" role="region" :aria-label="L.board.columns" tabindex="0">
      <BoardColumn v-for="st in stacks" :key="st[0]!.step.id" :sections="st" :by-subject="bySubject" :dimmed="filtered.dimmed" />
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
.where { min-width: 196px; }
.cardmode { display: inline-flex; align-items: center; gap: 8px; }
.cardmode .cap { font-size: 12px; color: var(--sk-ink2); white-space: nowrap; }
.cards { min-width: 150px; }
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
