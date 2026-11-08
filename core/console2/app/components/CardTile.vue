<script setup lang="ts">
import type { Card } from "~/data/types";
import { liveLine, liveMinutes, shortMinutes } from "~/utils/boardModel";
import { reframing, tileActions, tileMessage } from "~/utils/cards";
import { foldedCardParts } from "~/utils/foldedCard";
import { waitLine } from "~/utils/waiting";
import { tileSupervision } from "~/utils/supervisionBoard";
// `dim` : grisée par le filtre d'un superviseur sur le board (SUP-16, « Griser ») : la carte d'un autre, lisible mais en retrait.
const props = defineProps<{ card: Card; inline?: boolean; dim?: boolean }>();
const { session, folded, density, closable, snap } = useConsole();
const { closing, closeCard } = useCloseCard();
const s = computed(() => session(props.card.session));
const nowMs = useState<number>("now", () => Date.now());
// Ce que la carte consomme maintenant : une ou plusieurs sessions vivantes (build + review, par exemple).
const { of: liveOf, activity: activityOf } = useBoardLive();
const act = computed(() => activityOf(props.card));
const live = computed(() => liveOf(props.card.task));
const stage = computed(() => ({ step: props.card.step, phase: props.card.orchestrated?.phase, sinceMin: props.card.sinceMin }));
const liveText = computed(() => liveLine(live.value, props.card.orchestrated?.agents, stage.value));
// L'orchestrateur recadre : la balle est chez AIOps, la carte le dit (pas « à l'arrêt », pas « Faire avancer »).
const rf = computed(() => reframing(props.card));
// Go en réserve (Mode présence) : la carte attend exprès ; le cœur en dit la raison. Ni « arrêtée », ni « Relancer », ni « Faire avancer ».
const held = computed(() => (props.card.orchestrated?.held ? props.card.orchestrated.why : undefined));
// La demande de validation (étape validation) compte dans `orchestrated.awaiting` mais garde son affichage : ni bande « À toi » ni « répondre ».
const orchestratorAsks = computed(() => !!props.card.orchestrated?.awaiting && !props.card.orchestrated.validating && (props.card.step as string) !== "validation");
// Une carte orchestrée qui attend le Director (SUP-5, `waitingDirector`) est à toi aussi.
const needsYou = computed(() => props.card.step === "awaiting-verdict" || !!props.card.blocker || orchestratorAsks.value || !!props.card.waitingDirector);
// Une question à répondre (et non un verdict à trancher) : un blocage, une carte orchestrée qui attend hors de l'étape de verdict, ou une attente SUP-5 à répondre.
const question = computed(() => !!props.card.blocker || (orchestratorAsks.value && props.card.step !== "awaiting-verdict") || props.card.waitingDirector?.gesture === "answer");
// Une carte orchestrée qui attend le Director (SUP-5) : « T'attend depuis N min », en alerte quand le cœur la dit en retard.
const wait = computed(() => waitLine(props.card, nowMs.value));
// La supervision d'une carte du Guildery (SUP-16) : la vue partagée de GET /api/supervision (relue par le board, jamais par une tuile) ;
// la classe seulement quand elle demande un jugement, le task-master qui la garde, ses épisodes ouverts (un lien vers ses incidents).
const { view: supView } = useSupervision({ poll: false });
const supLine = computed(() => (props.card.context === "self" ? tileSupervision(supView.value, props.card.task, nowMs.value) : null));
const incidentsTo = computed(() => (supLine.value ? `/board/self?sup=${supLine.value.holder}&tab=incidents` : ""));
// En ligne (cartes d'un groupe, étapes terminées) ou densité « repliée » : une ligne, le nom d'abord.
const isFolded = computed(() => folded.value[props.card.task] ?? (props.inline || density.value === "compact"));
const toggle = () => (folded.value[props.card.task] = !isFolded.value);
const parts = computed(() => foldedCardParts(props.card));

// Copier l'identifiant : retour immédiat (coche) sans toast, annoncé aux lecteurs d'écran.
const copied = ref(false);
async function copyId() {
  try { await navigator.clipboard.writeText(props.card.task); } catch { /* presse-papier indisponible : le retour visuel reste */ }
  copied.value = true;
  setTimeout(() => (copied.value = false), 1400);
}

// La durée dit toujours de quoi elle parle : temps passé dans l'étape courante, ou délai de livraison pour une carte livrée.
const short = shortMinutes;
const landingQueued = computed(() => props.card.landing?.phase === "queued");
const landingSoon = computed(() => act.value === "landing-soon");
const landingLabel = computed(() => (landingSoon.value ? L.tile.landingSoon : landingQueued.value ? L.tile.landingQueued : L.tile.landingRunning));
const landingHint = computed(() => (landingSoon.value ? L.tile.landingSoonHint : landingQueued.value ? L.tile.landingQueuedHint : L.tile.landingRunningHint));
const landingMin = computed(() => Math.max(0, (nowMs.value - Date.parse(props.card.landing?.since ?? "")) / 60_000) || 0);
const age = computed(() => {
  const c = props.card;
  // La cible de délai est celle du cœur (`stats.targetDeliveryMs`) : sans elle, la durée est dite telle quelle, jamais en retard.
  const target = snap.value?.stats ? Math.round(snap.value.stats.targetDeliveryMs / 60_000) : undefined;
  if (c.step === "delivered" && c.deliveryMin) return { text: L.tile.deliveredIn(short(c.deliveryMin)), warn: target !== undefined && c.deliveryMin > target, title: `Délai de livraison : ${short(c.deliveryMin)} du Go à l'atterrissage${target !== undefined ? ` (cible ${short(target)})` : ""}. Livré ${ago(c.sinceMin)}.` };
  if (c.step === "rejected") return { text: `${L.tile.rejected} ${short(c.sinceMin)}`, warn: false, title: `Rejeté ${ago(c.sinceMin)}.` };
  const step = `« ${stepLabel(c.step)} »`;
  if (act.value === "needs-you" && wait.value) return { text: wait.value.text, warn: wait.value.overdue, title: `${c.waitingDirector!.cta} (${wait.value.text.toLowerCase()}). La carte est dans l'étape ${step}.` };
  if (act.value === "needs-you") { const long = c.sinceMin >= 60; return { text: `${L.tile.waitingSince} ${short(c.sinceMin)}`, warn: long, title: `${question.value ? "Une question attend ta réponse" : "Le cadrage attend ton verdict"} depuis ${short(c.sinceMin)}${long ? " : ça commence à être long" : ""}. La carte est dans l'étape ${step}.` }; }
  if (act.value === "live") { const l = live.value[0]!; return { text: `${L.tile.runningSince} ${short(liveMinutes(l, stage.value))}`, warn: false, title: `Une session ${l.role.toLowerCase()} tourne depuis ${short(l.minutes)} et consomme du quota. La carte est dans l'étape ${step} depuis ${short(c.sinceMin)}.` }; }
  if (act.value === "landing") { const q = c.landing?.phase === "queued"; return { text: `${q ? L.tile.landingQueued : L.tile.landingRunning} ${L.tile.sinceWord} ${short(landingMin.value)}`, warn: false, title: `${q ? L.tile.landingQueuedHint : L.tile.landingRunningHint}. La carte est dans l'étape ${step} depuis ${short(c.sinceMin)}.` }; }
  if (act.value === "landing-soon") return { text: `${L.tile.landingSoon} ${L.tile.sinceWord} ${short(c.sinceMin)}`, warn: false, title: `${L.tile.landingSoonHint}. La carte est dans l'étape ${step} depuis ${short(c.sinceMin)}.` };
  if (rf.value && (act.value === "pending" || act.value === "idle")) return { text: `${L.tile.reframing} ${L.tile.sinceWord} ${short(c.sinceMin)}`, warn: false, title: `${L.tile.reframingHint}. La carte est dans l'étape ${step} depuis ${short(c.sinceMin)}.` };
  if (held.value) return { text: `${L.tile.pendingShort} ${L.tile.sinceWord} ${short(c.sinceMin)}`, warn: false, title: `${held.value}. La carte est dans l'étape ${step} depuis ${short(c.sinceMin)}, elle attend exprès (elle n'est pas bloquée).` };
  if (act.value === "pending") return { text: `${L.tile.pendingShort} ${L.tile.sinceWord} ${short(c.sinceMin)}`, warn: false, title: `La carte est dans l'étape ${step} depuis ${short(c.sinceMin)}, sa session n'a pas encore démarré (elle n'est pas bloquée).` };
  return { text: `${act.value === "idle" ? L.tile.idleShort : L.tile.inStep} ${L.tile.sinceWord} ${short(c.sinceMin)}`, warn: false, title: `La carte est dans l'étape ${step} depuis ${short(c.sinceMin)}${act.value === "idle" ? ", et aucune session ne tourne pour elle" : ""}.` };
});
// Livraison arrêtée : portée par la carte (snapshot du cœur ou démo mock) ; le détail déjà chargé, s'il y en a un, a le dernier mot.
const coreCache = useState<Record<string, { view?: { delivery?: Parameters<typeof deliveryStatus>[1] } }>>("card-core", () => ({}));
// Le snapshot du cœur porte `blocked` (livraison arrêtée ou cadrage en échec) : lisible sans ouvrir la fiche.
const stopCause_ = computed(() => {
  const b = props.card.blocked;
  if (b) return b.pool ? `${L.tile.waitingSlot} : ${blockedHead(b).cause}` : b.kind === "framing" ? `cadrage en échec : ${b.reason}` : stopCause(b.reason);
  const d = cardDeliveryStatus(props.card, coreCache.value[props.card.task]?.view?.delivery);
  return d.kind === "stopped" ? d.cause : undefined;
});
const blockedLabel = computed(() => (props.card.blocked?.pool ? L.tile.waitingSlot : props.card.blocked?.kind === "framing" ? L.tile.framingFailed : L.tile.stopped));
const blockedTitle = computed(() => (props.card.blocked?.pool ? props.card.blocked.reason : props.card.blocked?.kind === "framing" ? `Cadrage en échec : ${props.card.blocked.reason}` : `Livraison arrêtée : ${stopCause_.value}`));
// La file de tests du cœur : une ligne d'état, et « Relancer » quand la suite est coincée (la carte n'est pas bloquée pour autant).
const queueLine = computed(() => (props.card.testQueue ? testQueueLine(props.card.testQueue, nowMs.value) : undefined));
// Sous le titre : ce que la carte dit d'elle (cause de l'arrêt, ce qui attend le Director, la réserve, la ligne vivante), choisi par `tileMessage`.
const msg = computed(() => tileMessage({
  stopCause: stopCause_.value, queueLine: queueLine.value, retryable: props.card.testQueue?.retryable,
  waitCta: props.card.waitingDirector?.cta, blocker: props.card.blocker, orchestratorAsks: orchestratorAsks.value, orchestratedWhy: props.card.orchestrated?.why,
  held: held.value, liveText: liveText.value || undefined,
}));
// Le pied : « Relancer » ou « Faire avancer » (une carte du Guildery sans session, hors blocage, réserve, attente et recadrage), « Ouvrir la carte », « Fermer » sur une carte bloquée seulement.
const actions = computed(() => tileActions({
  blocked: !!props.card.blocked, retryable: !!props.card.testQueue?.retryable, held: !!held.value, needsYou: needsYou.value, running: live.value.length > 0,
  reframing: !!rf.value, self: props.card.context === "self", step: props.card.step, closable: closable(props.card),
}));
// Le bandeau d'état, toujours en tête de la tuile dépliée : une seule ligne dit où en est la carte (le temps passé dans l'étape à droite).
const band = computed(() => {
  const c = props.card;
  if (stopCause_.value) return { kind: c.blocked?.pool ? "pending" : "bad", icon: "i-lucide-triangle-alert", label: blockedLabel.value, title: blockedTitle.value };
  if (rf.value) return { kind: "reframing", icon: "i-lucide-loader-circle", spin: true, label: L.tile.reframing, title: L.tile.reframingHint };
  if (act.value === "live") return { kind: "live", led: true, label: L.tile.running };
  if (act.value === "landing" || act.value === "landing-soon") return { kind: "landing", icon: "i-lucide-plane-landing", label: landingLabel.value, title: landingHint.value, phase: landingSoon.value ? "soon" : c.landing?.phase };
  if (act.value === "needs-you") return { kind: "you", icon: question.value ? "i-lucide-hand" : "i-lucide-gavel", label: L.tile.toYou };
  if (held.value) return { kind: "pending", icon: "i-lucide-clock", label: L.tile.held, title: held.value };
  if (act.value === "pending") return { kind: "pending", icon: "i-lucide-clock", label: L.tile.pending };
  if (act.value === "idle") return { kind: "idle", icon: "i-lucide-pause", label: L.tile.idle };
  return { kind: "done", icon: "i-lucide-circle-check", label: stepLabel(c.step) };
});
// Le squelette fixe (id, phase, temps total, coût cumulé, cloud/local) : mêmes places sur toute tuile, « — » quand une valeur manque.
const phaseText = computed(() => props.card.orchestrated?.phase ?? stepLabel(props.card.step));
const askCta = computed(() => (question.value ? L.tile.answerCta : L.tile.decideCta));
const prLabel = computed(() => (props.card.pr ? `#${props.card.pr.n}` : null));
const checkIcon = computed(() => ({ pass: "i-lucide-check", fail: "i-lucide-x", pending: "i-lucide-loader-circle" })[props.card.pr?.checks ?? "pending"]);
</script>

<template>
  <article class="card" :data-dim="dim || undefined" :data-step="card.step" :data-needs-you="needsYou || undefined" :data-overdue="card.waitingDirector?.overdue || undefined" :data-folded="isFolded || undefined" :data-activity="act" :data-reframing="rf || undefined">
    <span class="note" aria-hidden="true" />

    <!-- Replié : une ligne -->
    <div v-if="isFolded" class="row">
      <h3 class="title"><button type="button" class="stretch name" :aria-expanded="false" :title="card.title" @click="toggle">{{ parts.summary.label }}</button></h3>
      <span class="sig">
        <span v-if="stopCause_" class="stopped" :title="blockedTitle"><UIcon name="i-lucide-triangle-alert" class="size-3.5" aria-hidden="true" />{{ blockedLabel }}</span>
        <span v-if="queueLine" class="queue-dot" :title="queueLine" :aria-label="queueLine"><UIcon :name="card.testQueue?.state === 'running' ? 'i-lucide-flask-conical' : 'i-lucide-list-ordered'" class="size-3.5" /></span>
        <span v-if="card.unpublished" class="pub-dot" :title="L.tile.awaitingPublishHint" :aria-label="L.tile.awaitingPublishHint"><UIcon name="i-lucide-upload" class="size-3.5" /></span>
        <span v-if="rf" class="reframing-dot" :title="L.tile.reframingHint" :aria-label="L.tile.reframing"><UIcon name="i-lucide-loader-circle" class="size-3.5 spin" /></span>
        <span v-if="needsYou" class="pip" :title="L.tile.toYou" :aria-label="L.tile.toYou" />
        <span v-if="card.unread" class="unread" :title="L.tile.unread(card.unread)"><UIcon name="i-lucide-message-circle" class="size-3.5" />{{ card.unread }}</span>
        <UIcon v-if="card.where" :name="card.where === 'cloud' ? 'i-lucide-cloud' : 'i-lucide-laptop'" class="size-3.5" :title="L.tile.sessionOf(card.where)" />
        <span v-if="card.costUsd !== undefined" class="cost num" :title="L.tile.totalCost">{{ usd(card.costUsd) }}</span>
        <span v-if="live.length || s?.state === 'running'" class="live num" :title="liveText || L.tile.activeSession"><span class="led" data-state="running" />{{ live.length ? short(liveMinutes(live[0]!, stage)) : "" }}</span>
        <span v-else-if="act === 'landing' || act === 'landing-soon'" class="landing-dot" :data-phase="landingSoon ? 'soon' : undefined" :title="landingHint" :aria-label="landingLabel"><UIcon name="i-lucide-plane-landing" class="size-3.5" /></span>
        <span v-else-if="act === 'pending' && !rf" class="pending" :title="held || L.tile.pendingHint" :aria-label="L.tile.pendingShort"><UIcon name="i-lucide-clock" class="size-3" /></span>
        <span v-else-if="act === 'idle' && !rf" class="idle" :title="L.tile.idleHint" :aria-label="L.tile.idleShort"><UIcon name="i-lucide-pause" class="size-3" /></span>
      </span>
      <button type="button" class="fold" :aria-expanded="false" :aria-label="L.tile.expand" @click="toggle"><UIcon name="i-lucide-chevron-down" class="size-4" /></button>
      <p v-if="supLine" class="supl" data-testid="tile-supervision">
        <span v-if="supLine.cls" class="cls" :data-cls="supLine.cls.key" :title="`Classe de supervision : ${supLine.cls.text}`"><UIcon name="i-lucide-shield-alert" class="size-3.5" aria-hidden="true" />{{ supLine.cls.text }}</span>
        <span class="holder" :title="`Gardée par le task-master ${supLine.holder}`"><UIcon name="i-lucide-user-cog" class="size-3.5" aria-hidden="true" />{{ supLine.holder }}</span>
        <NuxtLink v-if="supLine.incidents" class="inc" :to="incidentsTo" :title="`Ses épisodes ouverts, dans la fiche de ${supLine.holder}`">{{ supLine.incidents }} incident{{ supLine.incidents > 1 ? "s" : "" }}</NuxtLink>
      </p>
    </div>

    <!-- Déplié : bandeau d'état, titre, message de l'état, squelette fixe, pied -->
    <div v-else class="body">
      <div class="band" :data-kind="band.kind" :data-phase="band.phase" :role="band.kind === 'done' ? undefined : 'status'" :title="band.title">
        <span v-if="band.led" class="led" data-state="running" />
        <UIcon v-else-if="band.icon" :name="band.icon" class="size-3.5" :class="band.spin && 'spin'" aria-hidden="true" />
        <b>{{ band.label }}</b>
        <span class="age num" :data-warn="age.warn || undefined" :title="age.title" tabindex="0">{{ age.text }}</span>
        <button type="button" class="fold" :aria-expanded="true" :aria-label="L.tile.fold" @click="toggle"><UIcon name="i-lucide-chevron-up" class="size-4" /></button>
      </div>
      <h3 class="title"><NuxtLink :to="`/board/tasks/${card.task}`" class="stretch" :title="card.title">{{ card.title }}</NuxtLink></h3>
      <p v-if="msg" class="msg" :data-kind="msg.kind" :title="msg.text">{{ msg.text }}</p>

      <p v-if="supLine" class="supl" data-testid="tile-supervision">
        <span v-if="supLine.cls" class="cls" :data-cls="supLine.cls.key" :title="`Classe de supervision : ${supLine.cls.text}`"><UIcon name="i-lucide-shield-alert" class="size-3.5" aria-hidden="true" />{{ supLine.cls.text }}</span>
        <span class="holder" :title="`Gardée par le task-master ${supLine.holder}`"><UIcon name="i-lucide-user-cog" class="size-3.5" aria-hidden="true" />{{ supLine.holder }}</span>
        <NuxtLink v-if="supLine.incidents" class="inc" :to="incidentsTo" :title="`Ses épisodes ouverts, dans la fiche de ${supLine.holder}`">{{ supLine.incidents }} incident{{ supLine.incidents > 1 ? "s" : "" }}</NuxtLink>
      </p>

      <!-- Le squelette : toujours là, toujours dans cet ordre, en petit -->
      <p class="sk" data-testid="tile-skeleton">
        <button type="button" class="id mono" :title="L.tile.copyId(card.task)" :aria-label="L.tile.copyIdAria(card.task)" @click="copyId"><span>{{ card.task }}</span><UIcon :name="copied ? 'i-lucide-check' : 'i-lucide-copy'" class="size-3 cp" /></button>
        <span class="phase" :title="L.tile.phase(phaseText)">{{ phaseText }}</span>
        <span class="v num" :title="L.tile.totalTime"><UIcon name="i-lucide-hourglass" class="size-3" aria-hidden="true" />{{ card.totalMin === undefined ? "—" : dur(card.totalMin) }}</span>
        <span class="v num" :title="L.tile.totalCost"><UIcon name="i-lucide-circle-dollar-sign" class="size-3" aria-hidden="true" />{{ card.costUsd === undefined ? "—" : usd(card.costUsd) }}</span>
        <span v-if="card.where" class="where" :data-where="card.where" :title="L.tile.sessionOf(card.where)"><UIcon :name="card.where === 'cloud' ? 'i-lucide-cloud' : 'i-lucide-laptop'" class="size-3" aria-hidden="true" />{{ card.where }}</span>
      </p>
      <div v-if="queueLine && msg?.text !== queueLine || s || card.publishPr || card.unpublished || prLabel || card.unread" class="meta">
        <span v-if="queueLine && msg?.text !== queueLine" class="m queue" :data-state="card.testQueue?.state" :title="queueLine"><UIcon :name="card.testQueue?.state === 'running' ? 'i-lucide-flask-conical' : 'i-lucide-list-ordered'" class="size-3.5" aria-hidden="true" />{{ queueLine }}</span>
        <span v-if="s" class="m" :data-state="s.state" :title="L.tile.sessionOf(s.id)"><span class="led" :data-state="s.state" />{{ s.state === "running" ? L.tile.sessionActive : s.state === "waiting-human" ? L.tile.sessionWaiting : s.state }}</span>
        <a v-if="card.awaitingMerge && card.publishPr" class="m pub" :href="card.publishPr.url" target="_blank" rel="noopener" :title="L.card.awaitingMergeHint" @click.stop><UIcon name="i-lucide-git-pull-request" class="size-3.5" />{{ L.tile.awaitingMerge }}<UIcon name="i-lucide-external-link" class="size-3" /></a>
        <span v-else-if="card.unpublished" class="m pub" :title="L.card.awaitingPublishHint"><UIcon name="i-lucide-upload" class="size-3.5" />{{ L.tile.awaitingPublish }}</span>
        <a v-if="card.publishPr && !card.awaitingMerge" class="m pr" :href="card.publishPr.url" target="_blank" rel="noopener" :title="L.tile.openPr" @click.stop><UIcon name="i-lucide-git-pull-request" class="size-3.5" />{{ L.tile.pr }}<UIcon name="i-lucide-external-link" class="size-3" /></a>
        <span v-if="prLabel" class="m mono" :title="`PR ${prLabel} · checks ${card.pr?.checks}`"><UIcon :name="checkIcon" class="size-3.5" :class="card.pr?.checks === 'pending' && 'spin'" />{{ prLabel }}</span>
        <span v-if="card.unread" class="m unread" :title="L.tile.unread(card.unread)"><UIcon name="i-lucide-message-circle" class="size-3.5" />{{ card.unread }}</span>
      </div>

      <!-- Le pied, d'un bord à l'autre : les cases de `tileActions`, puis « À toi » quand la carte attend le Directeur -->
      <div class="foot" role="group" :aria-label="card.title">
        <template v-for="a in actions" :key="a">
          <CardRetryButton v-if="a === 'retry'" class="cell retry" :task="card.task" size="xs" :orchestrated="!!card.orchestrated" />
          <CardPlayButton v-else-if="a === 'play'" class="cell play" :task="card.task" :orchestrated="!!card.orchestrated" />
          <NuxtLink v-else-if="a === 'open'" class="cell open" :to="`/board/tasks/${card.task}`" :aria-label="L.tile.openCardAria(card.task)"><UIcon name="i-lucide-arrow-up-right" class="size-3.5" aria-hidden="true" />{{ L.tile.openCard }}</NuxtLink>
          <button v-else type="button" class="cell close" :disabled="closing" :aria-label="L.tile.closeCard(card.task)" @click="closeCard(card.task)"><UIcon name="i-lucide-circle-x" class="size-3.5" aria-hidden="true" />{{ L.tile.close }}</button>
        </template>
        <NuxtLink v-if="needsYou" class="cell you" :to="`/board/tasks/${card.task}`" :title="L.tile.toYouAsk(question ? L.tile.answer : L.tile.decide)"><UIcon :name="question ? 'i-lucide-hand' : 'i-lucide-gavel'" class="size-3.5" aria-hidden="true" />{{ askCta }}</NuxtLink>
      </div>
    </div>
    <span class="sr-only" role="status">{{ copied ? L.tile.copied(card.task) : "" }}</span>
  </article>
</template>

<style scoped>
.supl { margin: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; font-size: 11.5px; min-width: 0; grid-column: 1 / -1; }
.supl .cls { display: inline-flex; align-items: center; gap: 4px; padding: 1px 8px 1px 6px; border-left: 3px solid var(--sk-warn); border-radius: 3px; background: color-mix(in oklab, var(--sk-warn) 14%, transparent); color: var(--sk-ink); font-weight: 600; white-space: nowrap; }
.supl .cls[data-cls="blocked"], .supl .cls[data-cls="restarts-spent"], .supl .cls[data-cls="budget"] { border-left-color: var(--sk-bad); background: color-mix(in oklab, var(--sk-bad) 12%, transparent); }
.supl .holder { display: inline-flex; align-items: center; gap: 4px; padding: 0 7px; border: 1px dashed var(--sk-line2); border-radius: 99px; font: 600 11px var(--sk-font-mono); color: var(--sk-ink2); white-space: nowrap; }
.supl .inc { position: relative; z-index: 2; color: var(--sk-warn); font-weight: 600; text-decoration: none; white-space: nowrap; } .supl .inc:hover { text-decoration: underline; }
.card { position: relative; display: flex; gap: 10px; padding: 10px 12px; color: var(--sk-ink); transition: transform .18s cubic-bezier(.2, .8, .2, 1), box-shadow .18s; }
.body { min-width: 0; flex: 1; display: flex; flex-direction: column; gap: 7px; }
.id { position: relative; z-index: 2; white-space: nowrap; display: inline-flex; align-items: center; gap: 5px; padding: 0; border: 0; background: transparent; color: var(--sk-ink3); font-size: 11px; letter-spacing: .04em; cursor: copy; }
.id .cp { opacity: .55; } .id:hover .cp, .id:focus-visible .cp { opacity: 1; }
.fold { position: relative; z-index: 2; display: grid; place-items: center; width: 22px; height: 22px; border: 0; border-radius: 3px; background: none; color: var(--sk-ink3); cursor: pointer; opacity: 0; }
.card:hover .fold, .card:focus-within .fold, .fold:focus-visible { opacity: 1; } .fold:hover { background: color-mix(in oklab, var(--sk-ink) 10%, transparent); color: var(--sk-ink); }
.title { margin: 0; font: var(--sk-title-weight) 14.5px/1.3 var(--sk-font-ui); letter-spacing: var(--sk-title-tracking); text-wrap: balance; overflow-wrap: anywhere; display: -webkit-box; -webkit-line-clamp: 2; line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.stretch { color: inherit; text-decoration: none; } .stretch::after { content: ""; position: absolute; inset: 0; } .stretch:focus-visible { outline: none; }
.card:has(.stretch:focus-visible) { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
/* Le message de l'état interne, juste sous le titre : la cause d'un arrêt, ce qui attend le Directeur, la raison d'une réserve, la ligne vivante. */
.msg { margin: 0; padding: 5px 9px; border-left: 3px solid var(--sk-line2); border-radius: 0 3px 3px 0; background: color-mix(in oklab, var(--sk-ink) 5%, transparent); color: var(--sk-ink); font-size: 12.5px; line-height: 1.38; overflow-wrap: anywhere; display: -webkit-box; -webkit-line-clamp: 4; line-clamp: 4; -webkit-box-orient: vertical; overflow: hidden; }
.msg[data-kind="blocked"] { border-left-color: var(--sk-bad); background: color-mix(in oklab, var(--sk-bad) 10%, transparent); }
.msg[data-kind="waiting"] { border-left-color: var(--sk-human); background: color-mix(in oklab, var(--sk-human) 13%, transparent); }
.msg[data-kind="held"] { border-left-style: dashed; color: var(--sk-ink2); }
.msg[data-kind="live"] { border-left-color: var(--sk-ok); background: color-mix(in oklab, var(--sk-ok) 9%, transparent); color: var(--sk-ink2); }
/* Le squelette fixe : en méta (--sk-ink3, 11 px), ni gras ni gros, toujours id · phase · temps · coût · cloud/local. */
.sk { margin: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 3px 10px; font-size: 11px; line-height: 1.3; color: var(--sk-ink3); min-width: 0; }
.sk .phase { min-width: 0; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.sk .v, .sk .where { display: inline-flex; align-items: center; gap: 3px; white-space: nowrap; }
.sk .where { margin-left: auto; padding: 0 6px 0 5px; border: 1px solid color-mix(in oklab, currentColor 35%, transparent); border-radius: 99px; font: 11px var(--sk-font-mono); }
.meta { display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 12px; color: var(--sk-ink2); }
/* Le pied : cases segmentées pleine largeur (variante C), au-dessus du lien étiré de la carte (.stretch::after). */
.foot { position: relative; z-index: 2; display: flex; flex-wrap: wrap; overflow: hidden; margin: 3px -12px -10px; border-top: 1px solid var(--sk-line); background: var(--sk-surface); }
.foot .cell { flex: 1 1 0; min-width: max-content; min-height: 36px; display: inline-flex; align-items: center; justify-content: center; gap: 5px; padding: 4px 8px; border: 0; border-radius: 0; background: transparent; color: var(--sk-ink2); font: 600 12px var(--sk-font-ui); text-decoration: none; white-space: nowrap; cursor: pointer; }
.foot .cell { margin: 0 0 -1px -1px; border-left: 1px solid var(--sk-line); box-shadow: 0 -1px 0 var(--sk-line); }
.foot .cell:hover:not(:disabled), .foot .cell:focus-visible { background: color-mix(in oklab, var(--sk-ink) 8%, transparent); color: var(--sk-ink); outline: none; } .foot .cell:focus-visible { box-shadow: inset 0 0 0 2px var(--sk-accent); } .foot .cell:disabled { opacity: .5; cursor: progress; }
.foot .retry { background: color-mix(in oklab, var(--sk-accent) 12%, transparent); color: var(--sk-accent); }
.foot .play { color: var(--sk-ink); }
.foot .you { flex-grow: 1.35; background: color-mix(in oklab, var(--sk-human) 88%, black); color: var(--sk-human-on); } html.dark .foot .you { background: var(--sk-human); }
.foot .you:hover, .foot .you:focus-visible { background: color-mix(in oklab, var(--sk-human) 78%, black); color: var(--sk-human-on); } html.dark .foot .you:hover { background: color-mix(in oklab, var(--sk-human) 85%, white); }
.foot .close { flex-grow: .8; }
@media (max-width: 480px) { .foot .cell { min-height: 42px; } }
.m { display: inline-flex; align-items: center; gap: 5px; }
.led { width: 6px; height: 6px; border-radius: 99px; background: var(--sk-ink3); display: inline-block; }
/* Le bandeau d'état, en tête : arrêtée (rouge plein), à toi (ambre plein), en cours (vert, balayage), atterrissage et cadrage (accent), en attente (pointillé), à l'arrêt (hachuré). */
.band { display: flex; align-items: center; gap: 7px; margin: -10px -12px 0; padding: 4px 8px 4px 12px; min-height: 30px; font-size: 12px; border-bottom: 1px solid transparent; }
.band b { font: 600 11px var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; white-space: nowrap; }
.band .age { margin-left: auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 11.5px; color: inherit; opacity: .85; } .band .age[data-warn] { opacity: 1; font-weight: 700; }
.band .fold { color: inherit; }
.band[data-kind="bad"] { background: var(--sk-bad-solid); color: var(--sk-bad-on); }
.band[data-kind="you"] { background: color-mix(in oklab, var(--sk-human) 88%, black); color: var(--sk-human-on); } html.dark .band[data-kind="you"] { background: var(--sk-human); }
.band[data-kind="live"] { background: color-mix(in oklab, var(--sk-ok) 15%, transparent); color: var(--sk-ok); border-bottom-color: color-mix(in oklab, var(--sk-ok) 35%, transparent); } .band[data-kind="live"] .led { background: var(--sk-ok); } .band[data-kind="live"] .age { color: var(--sk-ink2); }
.band[data-kind="landing"], .band[data-kind="reframing"] { color: var(--sk-accent); background: color-mix(in oklab, var(--sk-accent) 11%, transparent); border-bottom-color: color-mix(in oklab, var(--sk-accent) 35%, transparent); } .band[data-kind="landing"][data-phase="queued"], .band[data-kind="landing"][data-phase="soon"] { border-bottom-style: dashed; }
.band[data-kind="pending"] { color: var(--sk-ink2); border-bottom: 1px dashed var(--sk-line); }
.band[data-kind="idle"] { color: var(--sk-ink3); background: repeating-linear-gradient(135deg, transparent 0 6px, color-mix(in oklab, var(--sk-ink) 5%, transparent) 6px 12px); }
.band[data-kind="done"] { color: var(--sk-ink2); border-bottom: 1px solid var(--sk-line); }
.reframing-dot { display: inline-flex; color: var(--sk-accent); }
.landing-dot { display: inline-flex; color: var(--sk-accent); }
html[data-skin] .card[data-activity="live"] { border-radius: 0; box-shadow: 0 0 0 1px var(--sk-ok), 0 6px 18px -10px color-mix(in oklab, var(--sk-ok) 70%, transparent); }
/* Balayage animé en transform (composité) et non en background-position (repeint à chaque image) ; overflow: clip garde le trait dans la carte, sans rogner l'ombre de la carte elle-même. */
.card[data-activity="live"] { overflow: clip; }
.card[data-activity="live"]::after { content: ""; position: absolute; left: 0; top: 0; width: 40%; height: 2px; background: linear-gradient(90deg, transparent, var(--sk-ok) 50%, transparent); animation: sweep 1.8s linear infinite; pointer-events: none; }
@keyframes sweep { from { transform: translateX(-60%); } to { transform: translateX(210%); } }
.card[data-activity="idle"] { opacity: .72; } .card[data-activity="idle"]:hover { opacity: 1; } .card[data-reframing] { opacity: 1; }
.card[data-dim], .card[data-dim][data-activity] { opacity: .38; filter: grayscale(.85); } .card[data-dim]:hover { opacity: .75; }
.live { display: inline-flex; align-items: center; gap: 5px; padding: 0 7px; border-radius: 99px; background: var(--sk-ok); color: #fff; font-weight: 700; }
.live .led { background: #fff; }
.idle { display: inline-flex; color: var(--sk-ink3); }
.pending { display: inline-flex; color: var(--sk-ink2); }
.name { border: 0; background: none; padding: 0; font: inherit; text-align: left; cursor: pointer; }
.led[data-state="running"] { background: var(--sk-ok); animation: breathe 2s ease-in-out infinite; } .led[data-state="waiting-human"] { background: var(--sk-human); } .led[data-state="failed"] { background: var(--sk-bad); }
.stopped { display: inline-flex; align-items: center; gap: 4px; padding: 0 7px; border: 1px dashed var(--sk-bad); border-radius: 99px; color: var(--sk-bad); font-weight: 600; font-size: 11.5px; white-space: nowrap; }
.pub, .pub-dot { color: var(--sk-warn); font-weight: 600; }
.queue, .queue-dot { color: var(--sk-ink2); } .queue[data-state="queued"] { color: var(--sk-warn); }
a.pub, a.pr { position: relative; z-index: 2; text-decoration: none; } a.pub:hover, a.pr:hover { text-decoration: underline; }
a.pr { color: var(--sk-ink3); }
.cost { color: var(--sk-ink3); font-size: 11px; white-space: nowrap; } @media (max-width: 480px) { .cost { display: none; } }
.unread { color: var(--sk-accent); font-weight: 600; display: inline-flex; align-items: center; gap: 4px; }
.spin { animation: spin 1.4s linear infinite; } @keyframes spin { to { transform: rotate(360deg); } } @keyframes breathe { 50% { opacity: .35; } }
@media (prefers-reduced-motion: reduce) { .spin { animation: none; } }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }

/* ce qui attend l'humain : bande pleine au pied de la carte */
.ask { display: flex; align-items: center; gap: 8px; margin: 3px -12px -10px; padding: 8px 12px; background: color-mix(in oklab, var(--sk-human) 88%, black); color: var(--sk-human-on); font-size: 12.5px; font-weight: 700; }

/* replié : id, titre sur une ligne, signaux */
.row { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; align-items: center; gap: 8px; width: 100%; }
.row .title { display: block; white-space: nowrap; text-overflow: ellipsis; overflow: hidden; font-size: 13.5px; }
.sig { display: inline-flex; align-items: center; gap: 8px; font-size: 12px; }
.pip { width: 9px; height: 9px; border-radius: 99px; background: var(--sk-human); box-shadow: 0 0 0 3px color-mix(in oklab, var(--sk-human) 28%, transparent); }
.card[data-folded] { padding: 6px 8px 6px 10px; }
.card[data-folded][data-needs-you] .title { font-weight: 700; }
.card[data-overdue], html[data-skin] .card[data-overdue] { box-shadow: inset 3px 0 0 var(--sk-warn); }   /* en retard sur un Director présent (SUP-5) : au-dessus du fond d'un habillage */

/* ── Strip : bande teintée par étape ── */
html[data-skin="strip"] .card { background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); box-shadow: 0 1px 0 var(--sk-line); overflow: hidden; }
html[data-skin="strip"] .card[data-step="framing"] { background: var(--st-framing); }
html[data-skin="strip"] .card[data-step="awaiting-verdict"] { background: var(--st-awaiting-verdict); border-color: var(--sk-human); }
html[data-skin="strip"] .card[data-step="building"] { background: var(--st-building); }
html[data-skin="strip"] .card[data-step="review"] { background: var(--st-review); }
html[data-skin="strip"] .card[data-step="landing"] { background: var(--st-landing); }
html[data-skin="strip"] .card[data-step="delivered"] { background: var(--st-delivered); }
html[data-skin="strip"] .card[data-step="rejected"] { background: var(--st-rejected); }
html[data-skin="strip"] .card:hover { transform: translateY(-1px); box-shadow: 0 6px 14px -8px rgb(0 0 0 / .35); }
html[data-skin="strip"] .note { display: none; }

/* ── Partition : entrée de partition, tête de note par étape ── */
html[data-skin="partition"] .card { padding: 14px 4px 14px 2px; border-top: 1px solid var(--sk-line); border-radius: 0; background: transparent; }
html[data-skin="partition"] .card[data-folded] { padding: 8px 4px 8px 2px; }
html[data-skin="partition"] .card:hover { background: color-mix(in oklab, var(--sk-accent) 5%, transparent); }
html[data-skin="partition"] .title { font-family: var(--sk-font-display); font-size: 16.5px; line-height: 1.28; }
html[data-skin="partition"] .row .title { font-size: 15px; }
html[data-skin="partition"] .id { background: transparent; color: var(--sk-ink2); padding: 0; }
html[data-skin="partition"] .band { margin: 0; border-radius: 3px; }
html[data-skin="partition"] .foot { margin: 4px 0 0; border: 1px solid var(--sk-line); border-radius: 3px; overflow: hidden; }
html[data-skin="partition"] .note { flex: none; width: 13px; height: 9px; margin-top: 21px; border-radius: 50%; transform: rotate(-22deg); background: var(--note, var(--sk-ink3)); }
html[data-skin="partition"] .card[data-folded] .note { margin-top: 6px; }
html[data-skin="partition"] .card[data-step="framing"] .note { --note: var(--st-framing); background: transparent; border: 1.6px solid var(--st-framing); }
html[data-skin="partition"] .card[data-step="awaiting-verdict"] .note { --note: var(--st-awaiting-verdict); }
html[data-skin="partition"] .card[data-step="building"] .note { --note: var(--st-building); }
html[data-skin="partition"] .card[data-step="review"] .note { --note: var(--st-review); }
html[data-skin="partition"] .card[data-step="landing"] .note { --note: var(--st-landing); }
html[data-skin="partition"] .card[data-step="delivered"] .note { --note: var(--st-delivered); }
html[data-skin="partition"] .card[data-step="rejected"] .note { --note: var(--st-rejected); background: transparent; border: 1.6px solid var(--st-rejected); opacity: .7; }
html[data-skin="partition"] .card[data-needs-you] .note { box-shadow: 0 0 0 4px color-mix(in oklab, var(--sk-human) 20%, transparent); }
</style>
