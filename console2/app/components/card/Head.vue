<script setup lang="ts">
import type { Card, CardDetail } from "~/data/types";
const props = defineProps<{ card: Card; detail: CardDetail; siblings: { label: string; index: number; list: Card[]; prev?: Card; next?: Card } }>();

// Copier l'identifiant : retour immédiat (coche), annoncé aux lecteurs d'écran.
const copied = ref(false);
async function copyId() {
  try { await navigator.clipboard.writeText(props.card.task); } catch { /* presse-papier indisponible */ }
  copied.value = true;
  setTimeout(() => (copied.value = false), 1400);
}

const short = (min: number) => (min < 60 ? `${Math.max(1, Math.round(min))} min` : min < 1440 ? `${Math.floor(min / 60)} h ${String(Math.round(min % 60)).padStart(2, "0")}` : `${Math.floor(min / 1440)} j`);
const openQ = computed(() => props.detail.questions.filter((q) => q.status === "open").length);
const clock = useState("card-clock", () => Date.now());
const dstatus = computed(() => cardDeliveryStatus(props.card, props.detail.core?.delivery, clock.value));

// Pastille d'état : où en est la carte, depuis quand, et ce qui est attendu de toi.
const state = computed(() => {
  const c = props.card;
  if (c.step === "rejected") return { label: L.card.status.rejected, since: L.card.since(short(c.sinceMin)), ask: L.card.status.nothing, tone: "bad", icon: "i-lucide-circle-x" };
  if (c.step === "delivered") return { label: L.card.status.delivered, since: c.deliveryMin ? L.card.inMin(fmtDuration(c.deliveryMin)) : L.card.since(short(c.sinceMin)), ask: L.card.status.nothing, tone: "ok", icon: "i-lucide-circle-check" };
  const since = L.card.since(short(c.sinceMin));
  // Livraison arrêtée sans reprise : une carte bloquée ne se présente jamais comme saine ni comme un verdict à donner.
  if (dstatus.value.kind === "stopped") return { label: L.card.status.stopped, since: dstatus.value.sinceMin === undefined ? "" : L.card.since(short(dstatus.value.sinceMin)), ask: dstatus.value.cause ?? "", tone: "blocked", icon: "i-lucide-triangle-alert" };
  // AIOps recadre avec ta réponse ou ta note (Ajuster) : la carte est en « Cadrage », rien n'est à toi ; elle revient à « À trancher » au
  // cadrage réécrit (proposition 2026-11-04-d12).
  // Sur un Ajuster plus récent que ta dernière réponse, c'est ta note (la règle de la passerelle, steps.adjusting) ; sinon ta réponse.
  if (c.framing?.status === "adjusting" && c.step === "framing") {
    const latest = (mins: number[]) => (mins.length ? Math.min(...mins) : Infinity);
    const answer = latest(props.detail.questions.flatMap((q) => (q.status === "answered" && q.answer ? [q.answer.atMin] : [])));
    const byNote = !(answer < Infinity && answer <= latest(props.detail.journal.filter((e) => e.kind === "verdict" && e.text.startsWith("Recadrage demandé")).map((e) => e.atMin)));
    return { label: stepLabel(c.step), since, ask: `Rien à faire : AIOps recadre avec ${byNote ? "ta note" : "ta réponse"}`, tone: "calm", icon: "i-lucide-hourglass" };
  }
  // Refusée à « À valider » (Ajuster) : sa note est repartie à la session de la carte, qui redépose son avant/après.
  if (c.framing?.status === "adjusting" && c.step !== "awaiting-verdict") {
    const n = ((c.framing as { note?: string }).note ?? "").trim();
    return { label: "Recalée", since, ask: `Ta note est repartie à sa session${n ? ` : « ${n.length > 140 ? `${n.slice(0, 140)}…` : n} »` : ""}. Elle redépose son avant/après, puis revient à valider.`, tone: "calm", icon: "i-lucide-pencil-line" };
  }
  if ((c.step as string) === "validation") return { label: stepLabel(c.step), since, ask: "À toi : valider l'avant/après", tone: c.sinceMin >= 60 ? "late" : "human", icon: "i-lucide-gavel" };
  if (c.step === "awaiting-verdict") return { label: stepLabel(c.step), since, ask: L.card.status.decide, tone: c.sinceMin >= 60 ? "late" : "human", icon: "i-lucide-gavel" };
  if (c.blocker || openQ.value) return { label: stepLabel(c.step), since, ask: L.card.status.answer, tone: "human", icon: "i-lucide-hand" };
  if (c.landing) return { label: c.landing.phase === "queued" ? L.card.status.landingQueued : L.card.status.landingRunning, since: L.card.since(short(Math.max(0, (clock.value - Date.parse(c.landing.since)) / 60_000) || 0)), ask: c.landing.phase === "queued" ? L.card.status.landingQueuedAsk : L.card.status.landingAsk, tone: "calm", icon: "i-lucide-plane-landing" };
  return { label: stepLabel(c.step), since, ask: c.orchestrated?.why ?? L.card.status.running, tone: "calm", icon: "i-lucide-loader-circle" };
});

// « Où en est-on ? » : ouvre le fil de la tâche et y pose la demande de point ; la réponse de l'agent s'y affiche.
const { can, askStatus, isSending, closed } = useCardDetail(props.card.task);
const route = useRoute();
const toast = useToast();
const asking = computed(() => isSending("ask"));
async function askPoint() {
  await navigateTo({ path: route.path, query: { ...route.query, vue: "orchestration" } }, { replace: true });
  const r = await askStatus();
  if (!r.ok) toast.add({ title: L.card.askNotSent, description: r.message, color: "error", icon: "i-lucide-circle-alert" });
}

const go = (c?: Card) => c && navigateTo(`/board/tasks/${c.task}`);
defineShortcuts({ j: () => go(props.siblings.next), k: () => go(props.siblings.prev) });
const near = computed(() => props.siblings.list.length > 0);
const total = computed(() => props.siblings.list.length + 1);
const all = computed(() => { const l = [...props.siblings.list]; l.splice(Math.max(0, props.siblings.index - 1), 0, props.card); return l; });
const sinceOf = (c: Card) => (c.step === "delivered" && c.deliveryMin ? L.card.deliveredIn(fmtDuration(c.deliveryMin)) : L.card.since(short(c.sinceMin)));
</script>

<template>
  <header class="head">
    <div class="idrow">
      <button type="button" class="id mono" :title="L.tile.copyId(card.task)" :aria-label="L.tile.copyIdAria(card.task)" @click="copyId"><span>{{ card.task }}</span><UIcon :name="copied ? 'i-lucide-check' : 'i-lucide-copy'" class="size-3 cp" /></button>
      <ContextChip :context="card.context" size="md" />
      <span v-if="card.theme" class="ctx">{{ card.theme }}</span>
      <span v-if="card.orchestrated" class="mode" :title="L.tile.orchestratedHint"><UIcon name="i-lucide-workflow" class="size-3.5" aria-hidden="true" />{{ L.tile.orchestrated }}</span>
      <span v-if="card.orchestrated?.phase" class="phase">{{ L.tile.phase(card.orchestrated.phase) }}</span>

      <nav v-if="near" class="nav" :aria-label="L.card.near">
        <UTooltip :text="L.card.prev" :kbds="['k']"><UButton icon="i-lucide-chevron-left" color="neutral" variant="ghost" size="xs" :aria-label="L.card.prev" :disabled="!siblings.prev" @click="go(siblings.prev)" /></UTooltip>
        <UPopover :content="{ align: 'end', side: 'bottom' }">
          <button type="button" class="pos" :aria-label="`Cartes proches : ${siblings.index} sur ${total}, ${siblings.label}`">
            <span class="num">{{ siblings.index }} / {{ total }}</span><span class="theme">{{ siblings.label }}</span><UIcon name="i-lucide-chevrons-up-down" class="size-3.5" />
          </button>
          <template #content>
            <ul class="near" :aria-label="L.card.near">
              <li v-for="c in all" :key="c.task">
                <NuxtLink :to="`/board/tasks/${c.task}`" class="near-item" :aria-current="c.task === card.task ? 'page' : undefined">
                  <span class="pip" :style="{ background: stepTint(c.step) }" :title="stepLabel(c.step)" />
                  <span class="mono nid">{{ c.task }}</span>
                  <span class="ntitle">{{ c.title }}</span>
                  <span class="nsince num">{{ sinceOf(c) }}</span>
                </NuxtLink>
              </li>
            </ul>
          </template>
        </UPopover>
        <UTooltip :text="L.card.next" :kbds="['j']"><UButton icon="i-lucide-chevron-right" color="neutral" variant="ghost" size="xs" :aria-label="L.card.next" :disabled="!siblings.next" @click="go(siblings.next)" /></UTooltip>
      </nav>
    </div>

    <div class="titlerow">
      <h1 :title="card.title">{{ card.title }}</h1>
      <div class="state" :data-tone="state.tone" role="status">
        <UIcon :name="state.icon" class="size-4 ic" :class="state.tone === 'calm' && 'spin'" aria-hidden="true" />
        <span class="l1"><b>{{ state.label }}</b> <span class="num">{{ state.since }}</span></span>
        <span class="sep" aria-hidden="true" />
        <span class="l2">{{ state.ask }}</span>
      </div>
      <UButton v-if="can.ask && !closed" icon="i-lucide-message-circle-question" label="Où en est-on ?" color="neutral" variant="outline" size="sm" :loading="asking" :disabled="asking" class="self-center" @click="askPoint" />
      <UnblockButton :thread="cardUnblock(card)" :about="card.task.startsWith('gh-') ? `${card.context} #${card.task.slice(3)}` : `carte ${card.task}`" />
    </div>
    <p v-if="detail.description" class="desc">{{ detail.description }}</p>
    <span class="sr-only" role="status">{{ copied ? `Identifiant ${card.task} copié` : "" }}</span>
  </header>
</template>

<style scoped>
.head { display: flex; flex-direction: column; gap: 12px; }
.idrow { display: flex; align-items: center; gap: 12px; font-size: 12.5px; color: var(--sk-ink2); min-height: 28px; }
.id { display: inline-flex; align-items: center; gap: 5px; padding: 1px 6px; border: 0; border-radius: 3px; background: var(--sk-ink); color: var(--sk-ground); font-size: 12px; font-weight: 600; letter-spacing: .04em; cursor: copy; }
.mode { display: inline-flex; align-items: center; gap: 4px; padding: 1px 8px; border-radius: 999px; background: var(--sk-sunk); color: var(--sk-ink); font-weight: 600; font-size: 12px; white-space: nowrap; }
.phase { color: var(--sk-ink2); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
.id .cp { opacity: .55; } .id:hover .cp, .id:focus-visible .cp { opacity: 1; }
html[data-skin="partition"] .id { background: transparent; color: var(--sk-ink2); padding: 0 2px; }
.nav { margin-left: auto; display: flex; align-items: center; gap: 2px; }
.pos { display: inline-flex; align-items: center; gap: 8px; padding: 3px 8px; border: 1px solid transparent; border-radius: var(--sk-radius); background: none; color: var(--sk-ink); font-size: 12.5px; cursor: pointer; }
.pos:hover { background: var(--sk-sunk); border-color: var(--sk-line); }
.pos .theme { color: var(--sk-ink2); max-width: 22ch; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.near { margin: 0; padding: 4px; list-style: none; width: min(460px, 92vw); max-height: 60vh; overflow: auto; }
.near-item { display: grid; grid-template-columns: 10px auto 1fr auto; gap: 10px; align-items: center; padding: 8px 10px; border-radius: var(--sk-radius); color: var(--sk-ink); text-decoration: none; font-size: 13px; }
.near-item:hover, .near-item:focus-visible { background: var(--sk-sunk); outline: none; }
.near-item[aria-current="page"] { background: var(--sk-sunk); font-weight: 600; }
.pip { width: 10px; height: 10px; border-radius: 99px; border: 1px solid var(--sk-line2); }
.nid { font-size: 11.5px; color: var(--sk-ink2); }
.ntitle { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.nsince { font-size: 11.5px; color: var(--sk-ink3); white-space: nowrap; }
.titlerow { display: flex; align-items: baseline; flex-wrap: wrap; gap: 8px 18px; }
h1 { margin: 0; max-width: 48ch; font: var(--sk-title-weight) 30px/1.15 var(--sk-font-display); letter-spacing: var(--sk-title-tracking); text-wrap: balance; overflow-wrap: anywhere; display: -webkit-box; -webkit-line-clamp: 2; line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.desc { margin: 0; max-width: 65ch; font-size: 14.5px; line-height: 1.5; color: var(--sk-ink2); text-wrap: pretty; display: -webkit-box; -webkit-line-clamp: 2; line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.state { display: inline-flex; align-items: center; gap: 8px; padding: 5px 12px 5px 9px; border: 1px solid var(--sk-line2); border-radius: 99px; background: var(--sk-raised); color: var(--sk-ink); font-size: 13.5px; align-self: center; }
.sep { width: 1px; height: 14px; background: var(--sk-line2); }
.l1 .num { color: var(--sk-ink2); }
.l2 { color: var(--sk-ink2); }
.state[data-tone="human"], .state[data-tone="late"] { border-color: var(--sk-human); background: var(--sk-human-bg); }
.state[data-tone="human"] .ic, .state[data-tone="late"] .ic { color: var(--sk-human); }
.state[data-tone="human"] .l2, .state[data-tone="late"] .l2 { color: var(--sk-ink); font-weight: 600; }
.state[data-tone="late"] .l1 .num { color: var(--sk-warn); font-weight: 600; }
.state[data-tone="ok"] .ic { color: var(--sk-ok); }
.state[data-tone="bad"] { border-color: var(--sk-bad); } .state[data-tone="bad"] .ic { color: var(--sk-bad); }
.state[data-tone="blocked"] { border: 2px dashed var(--sk-bad); background: color-mix(in oklab, var(--sk-bad) 9%, var(--sk-raised)); max-width: 100%; align-items: flex-start; border-radius: 12px; }
.state[data-tone="blocked"] .ic { color: var(--sk-bad); margin-top: 2px; } .state[data-tone="blocked"] .l1 b { color: var(--sk-bad); }
.state[data-tone="blocked"] .l2 { color: var(--sk-ink); font-weight: 600; }
.state[data-tone="blocked"] .sep { align-self: stretch; height: auto; }
.state[data-tone="calm"] .ic { color: var(--sk-accent); }
</style>
