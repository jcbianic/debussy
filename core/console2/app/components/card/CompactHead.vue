<script setup lang="ts">
import type { Card, CardDetail, StepId, Tokens } from "~/data/types";
const props = defineProps<{ card: Card; detail: CardDetail; siblings: { prev?: Card; next?: Card; index: number; list: Card[] }; shown: boolean; totals?: { tokens: Tokens; cost: number } }>();
// Tokens et coût : seulement si le cœur les produit et que la carte en a consommé.
const gateway = useCapabilities();   // dans setup() : un `useCapabilities()` dans un computed s'exécute hors composant (avertissement inject())
const usage = computed(() => (gateway.has("card-usage") && props.totals && (props.totals.tokens.in + props.totals.tokens.out > 0 || props.totals.cost > 0) ? props.totals : undefined));
const focus = defineModel<StepId | null>("focus", { default: null });

const copied = ref(false);
async function copyId() {
  try { await navigator.clipboard.writeText(props.card.task); } catch { /* presse-papier indisponible */ }
  copied.value = true;
  setTimeout(() => (copied.value = false), 1400);
}
const short = (min: number) => (min < 60 ? `${Math.max(1, Math.round(min))} min` : min < 1440 ? `${Math.floor(min / 60)} h ${String(Math.round(min % 60)).padStart(2, "0")}` : `${Math.floor(min / 1440)} j`);
const openQ = computed(() => props.detail.questions.filter((q) => q.status === "open").length);
const dstatus = computed(() => cardDeliveryStatus(props.card, props.detail.core?.delivery));
const stopped = computed(() => dstatus.value.kind === "stopped");
const ask = computed(() => {
  const c = props.card;
  if (c.step === "awaiting-verdict") return "À toi";
  if (c.blocker || openQ.value) return "À toi";
  return "";
});
const tone = computed(() => (stopped.value ? "blocked" : ask.value ? "human" : props.card.step === "delivered" ? "ok" : props.card.step === "rejected" ? "bad" : "calm"));
const toggle = (id: StepId) => (focus.value = focus.value === id ? null : id);
const go = (c?: Card) => c && navigateTo(`/board/tasks/${c.task}`);
const near = computed(() => props.siblings.list.length > 0);
</script>

<template>
  <div class="anchor">
    <div class="bar" :data-shown="shown || undefined" :inert="!shown" role="region" aria-label="Rappel de la carte">
      <ContextChip :context="card.context" size="sm" />
      <button type="button" class="id mono" :title="`Copier ${card.task}`" :aria-label="`Copier l'identifiant ${card.task}`" @click="copyId"><span>{{ card.task }}</span><UIcon :name="copied ? 'i-lucide-check' : 'i-lucide-copy'" class="size-3 cp" /></button>
      <span class="title" :title="card.title">{{ card.title }}</span>
      <span class="state" :data-tone="tone">
        <template v-if="stopped"><UIcon name="i-lucide-triangle-alert" class="size-3.5 warn-ic" aria-hidden="true" /><b>Livraison arrêtée</b><span class="cause" :title="dstatus.cause">{{ dstatus.cause }}</span></template>
        <b v-else>{{ stepLabel(card.step) }}</b><span v-if="!stopped" class="num since">{{ short(card.sinceMin) }}</span><span v-if="ask" class="ask">{{ ask }}</span>
      </span>
      <span v-if="usage" class="use num" :title="`${fmtTokens(usage.tokens.in + usage.tokens.out)} tokens (entrée + sortie), ${fmtCost(usage.cost)}`">{{ fmtTokens(usage.tokens.in + usage.tokens.out) }} · {{ fmtCost(usage.cost) }}</span>
      <div class="frise" role="group" aria-label="Étapes">
        <button
          v-for="s in detail.steps" :key="s.step" type="button" class="seg" :data-state="s.status" :data-focus="focus === s.step || undefined"
          :style="{ '--tint': stepTint(s.step) }" :aria-pressed="focus === s.step" :aria-label="stepLabel(s.step)"
          :title="`${stepLabel(s.step)}${s.status === 'now' ? ' (en cours)' : s.status === 'planned' ? ' (planifiée)' : ''}`" @click="toggle(s.step)"
        />
      </div>
      <nav v-if="near" class="nav" aria-label="Cartes proches">
        <UButton icon="i-lucide-chevron-left" color="neutral" variant="ghost" size="xs" aria-label="Carte précédente" :disabled="!siblings.prev" @click="go(siblings.prev)" />
        <UButton icon="i-lucide-chevron-right" color="neutral" variant="ghost" size="xs" aria-label="Carte suivante" :disabled="!siblings.next" @click="go(siblings.next)" />
      </nav>
    </div>
  </div>
</template>

<style scoped>
/* Ancre de hauteur nulle : le collant ne réserve aucune place quand la barre est masquée. */
.anchor { position: sticky; top: 52px; z-index: 15; height: 0; margin: 0 -28px -20px; }
.bar { position: absolute; inset: 0 0 auto 0; height: 44px; display: flex; align-items: center; gap: 12px; padding: 0 28px; background: var(--sk-surface); border-bottom: 1px solid var(--sk-line); font-size: 13px; opacity: 0; transform: translateY(-8px); pointer-events: none; transition: opacity .18s cubic-bezier(.2, .8, .2, 1), transform .18s cubic-bezier(.2, .8, .2, 1); }
.bar[data-shown] { opacity: 1; transform: none; pointer-events: auto; }
.id { display: inline-flex; align-items: center; gap: 5px; padding: 1px 6px; border: 0; border-radius: 3px; background: var(--sk-ink); color: var(--sk-ground); font-size: 12px; font-weight: 600; letter-spacing: .04em; cursor: copy; flex: none; }
.id .cp { opacity: .55; } .id:hover .cp, .id:focus-visible .cp { opacity: 1; }
.id:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
html[data-skin="partition"] .id { background: transparent; color: var(--sk-ink2); padding: 0 2px; }
.title { flex: 1 1 120px; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; color: var(--sk-ink); }
.state { flex: none; display: inline-flex; align-items: center; gap: 7px; padding: 2px 10px; border: 1px solid var(--sk-line2); border-radius: 99px; color: var(--sk-ink); background: var(--sk-raised); }
.since { color: var(--sk-ink2); }
.ask { font-weight: 700; }
.state[data-tone="blocked"] { border: 1.5px dashed var(--sk-bad); background: color-mix(in oklab, var(--sk-bad) 9%, var(--sk-raised)); max-width: 40ch; min-width: 0; overflow: hidden; }
.state b { white-space: nowrap; flex: none; }
.warn-ic { color: var(--sk-bad); flex: none; } .cause { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--sk-ink2); }
.state[data-tone="human"] { border-color: var(--sk-human); background: var(--sk-human-bg); }
.state[data-tone="ok"] { border-color: var(--sk-ok); } .state[data-tone="bad"] { border-color: var(--sk-bad); }
.use { flex: none; font-size: 12px; color: var(--sk-ink2); white-space: nowrap; }
.frise { flex: none; display: flex; gap: 3px; }
.seg { width: 26px; height: 12px; padding: 0; border: 1px solid var(--sk-line2); border-radius: 3px; background: none; cursor: pointer; }
.seg[data-state="done"] { background: color-mix(in oklab, var(--tint) 60%, var(--sk-ink)); border-color: transparent; }
.seg[data-state="now"] { background: var(--sk-accent); border-color: var(--sk-accent); }
.seg[data-state="planned"] { border-style: dashed; }
.seg:hover { border-color: var(--sk-ink); }
.seg[data-focus] { outline: 2px solid var(--sk-ink); outline-offset: 1px; }
.seg:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
.nav { flex: none; display: flex; gap: 2px; }
@media (max-width: 900px) { .frise, .state .since, .use, .state .cause { display: none; } }
</style>
