<script setup lang="ts">
import type { Card, CardDetail, StepId, Tokens } from "~/data/types";
const props = defineProps<{ card: Card; detail: CardDetail; totals: { min: number; humanWaitMin: number; tokens: Tokens; cost: number } }>();
const focus = defineModel<StepId | null>("focus", { default: null });

// Largeur ~ √durée, avec un plancher lisible : fr bornés, pas de calc.
const cols = computed(() => props.detail.steps.map((s) => `minmax(104px, ${Math.min(5, Math.max(1, Math.sqrt(s.min) / 2.2)).toFixed(2)}fr)`).join(" "));
const tok = (t: Tokens) => t.in + t.out;
const toggle = (id: StepId) => (focus.value = focus.value === id ? null : id);
const reduced = computed(() => !!props.detail.reduced);
// Tokens et coût : seulement si le cœur les produit (sinon des « 0 k » seraient faux).
const gateway = useCapabilities();   // dans setup() : un `useCapabilities()` dans un computed s'exécute hors composant (avertissement inject())
const usage = computed(() => gateway.has("card-usage"));
// Une étape à venir sans estimation du cœur n'affiche aucune durée.
const dur = (s: { status: string; min: number }) => (s.min === 0 && s.status !== "now" ? "" : `${s.status === "planned" ? "~ " : ""}${fmtDuration(s.min)}`);
const rejected = computed(() => props.card.step === "rejected");
</script>

<template>
  <section class="strip" :aria-label="L.card.strip.title">
    <div class="top">
      <span class="cap">{{ L.card.strip.caption }}</span>
      <p v-if="!reduced" class="totals num" :aria-label="L.card.strip.totals">
        <span>{{ L.card.strip.time }} <b>{{ fmtDuration(totals.min) }}</b></span>
        <span>{{ L.card.strip.humanWait }} <b>{{ fmtDuration(totals.humanWaitMin) }}</b></span>
        <template v-if="usage && (tok(totals.tokens) || totals.cost)">
          <span>{{ L.card.strip.tokens }} <b>{{ fmtTokens(tok(totals.tokens)) }}</b></span>
          <span>{{ L.card.strip.cost }} <b>{{ fmtCost(totals.cost) }}</b></span>
        </template>
      </p>
    </div>
    <div class="segs" :style="{ gridTemplateColumns: cols }">
      <button
        v-for="s in detail.steps" :key="s.step" type="button" class="seg"
        :data-state="rejected && s.status === 'now' ? 'bad' : s.status" :data-focus="focus === s.step || undefined"
        :aria-pressed="focus === s.step" :title="focus === s.step ? L.card.strip.removeFocus : L.card.strip.openStep(stepLabel(s.step))"
        @click="toggle(s.step)"
      >
        <span class="bar" :style="{ '--tint': stepTint(s.step) }" />
        <span class="lbl">
          <UIcon v-if="s.status === 'done'" name="i-lucide-check" class="size-3.5 mark" />
          <span v-else-if="s.status === 'now'" class="live" aria-hidden="true" />
          <UIcon v-else name="i-lucide-circle-dashed" class="size-3.5 mark" />
          {{ stepLabel(s.step) }}<span class="sr-only"> ({{ s.status === "done" ? "faite" : s.status === "now" ? "en cours" : "planifiée" }})</span>
        </span>
        <span v-if="reduced" class="dur num">{{ s.status === "now" ? `depuis ${fmtDuration(card.sinceMin)}` : "" }}</span>
        <span v-else class="dur num">{{ dur(s) }}<template v-if="usage && tok(s.tokens)"> · {{ s.status === "planned" ? "~ " : "" }}{{ fmtTokens(tok(s.tokens)) }}</template></span>
      </button>
    </div>
  </section>
</template>

<style scoped>
.strip { display: flex; flex-direction: column; gap: 8px; }
.top { display: flex; align-items: baseline; flex-wrap: wrap; justify-content: space-between; gap: 4px 20px; }
.cap { font-size: 12px; color: var(--sk-ink3); }
.totals { margin: 0; display: flex; flex-wrap: wrap; gap: 2px 20px; font-size: 12.5px; color: var(--sk-ink2); }
.totals b { color: var(--sk-ink); font-weight: 600; margin-left: 3px; }
.segs { display: grid; gap: 4px; overflow-x: auto; padding-bottom: 2px; }
.seg { display: flex; flex-direction: column; gap: 4px; min-width: 0; padding: 0 0 8px; border: 0; background: none; color: var(--sk-ink2); text-align: left; cursor: pointer; font: inherit; border-radius: 3px; }
.bar { display: block; height: 8px; border-radius: 2px; border: 1px solid var(--sk-line2); margin-bottom: 4px; }
.seg[data-state="done"] .bar { background: color-mix(in oklab, var(--tint) 70%, var(--sk-ink)); border-color: color-mix(in oklab, var(--tint) 55%, var(--sk-ink)); }
.seg[data-state="now"] .bar, .seg[data-state="bad"] .bar { height: 12px; margin-bottom: 0; border-radius: 3px; }
.seg[data-state="now"] .bar { background: var(--sk-accent); border-color: var(--sk-accent); }
.seg[data-state="bad"] .bar { background: var(--sk-bad); border-color: var(--sk-bad); }
.seg[data-state="planned"] .bar { background: transparent; border: 1.5px dashed var(--sk-ink3); }
.lbl { display: inline-flex; align-items: center; gap: 5px; font-size: 13px; font-weight: 600; color: var(--sk-ink); padding: 0 2px; }
.mark { flex: none; } .seg[data-state="done"] .mark { color: var(--sk-ok); }
.live { width: 9px; height: 9px; border-radius: 99px; border: 2px solid var(--sk-accent); background: color-mix(in oklab, var(--sk-accent) 30%, transparent); animation: pulse 2s ease-out infinite; }
@keyframes pulse { 0% { box-shadow: 0 0 0 0 color-mix(in oklab, var(--sk-accent) 50%, transparent); } 100% { box-shadow: 0 0 0 7px transparent; } }
.seg[data-state="now"] .lbl { font-weight: 700; }
.dur { font-size: 12px; color: var(--sk-ink); padding: 0 2px; white-space: nowrap; }
.seg[data-state="planned"] .lbl { font-weight: 500; color: var(--sk-ink3); }
.seg[data-state="planned"] .dur { color: var(--sk-ink3); }
.seg:hover .lbl { text-decoration: underline; text-underline-offset: 3px; }
.seg:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
.seg[data-focus] { background: var(--sk-sunk); box-shadow: inset 0 -2px 0 var(--sk-accent); }
</style>
