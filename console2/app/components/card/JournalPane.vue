<script setup lang="ts">
import type { Card, CardDetail, JournalEvent, StepId } from "~/data/types";
const props = defineProps<{ card?: Card; detail: CardDetail; focus: StepId | null }>();

const ICONS: Record<JournalEvent["kind"], string> = { step: "i-lucide-flag", session: "i-lucide-terminal", verdict: "i-lucide-gavel", question: "i-lucide-message-circle-question", pr: "i-lucide-git-pull-request", message: "i-lucide-message-square" };
const KINDS: Record<JournalEvent["kind"], string> = { step: "Étape", session: "Session", verdict: "Verdict", question: "Question", pr: "Pull request", message: "Message" };

const events = computed(() => (props.focus ? props.detail.journal.filter((e) => e.step === props.focus) : props.detail.journal));
// Groupes d'étape successifs, le plus récent d'abord (l'ordre du journal).
const groups = computed(() => {
  const out: { step: StepId; items: JournalEvent[] }[] = [];
  for (const e of events.value) {
    const g = out[out.length - 1];
    if (g && g.step === e.step) g.items.push(e); else out.push({ step: e.step, items: [e] });
  }
  return out;
});

// Une carte orchestrée (sa fiche porte `timeline`) : le Journal est la frise des phases ; sinon, la liste d'aujourd'hui.
const model = computed(() => timelineModel(props.detail.core?.timeline, { delivered: props.card ? props.card.step === "delivered" : false, ...(props.card?.blocked ? { blocked: props.card.blocked.reason } : {}) }));
const KIND_LABEL: Record<TimeKind, string> = { work: "Travail", wait: "Attente du Directeur", system: "Système" };
const KIND_CLASS: Record<TimeKind, string> = { work: "kw", wait: "kd", system: "ks" };
const KINDS3: TimeKind[] = ["work", "wait", "system"];
const barLabel = (secs: TimeSplit) => KINDS3.filter((k) => secs[k] > 0).map((k) => `${KIND_LABEL[k]} ${fmtSec(secs[k])}`).join(", ");
// Une phase en friction est dépliée d'office ; le clic de l'utilisateur garde le dernier mot.
const toggled = ref<Record<string, boolean>>({});
const isOpen = (p: PhaseModel) => toggled.value[p.key] ?? p.open;
const toggle = (p: PhaseModel) => { toggled.value = { ...toggled.value, [p.key]: !isOpen(p) }; };
const ROW_ICON_CLASS = (r: TimelineRow) => (r.refusal ? "ic-bad" : r.tone === "wait" ? "ic-d" : r.tone === "system" ? "ic-s" : r.tone === "work" ? "ic-w" : "ic-o");
</script>

<template>
  <div v-if="model" class="jr tl3">
    <section class="quick" aria-label="Où est passé le temps">
      <p class="sec-t">Où est passé le temps</p>
      <p class="big"><template v-for="(part, i) in model.summary" :key="i"><b v-if="part.bold" class="num">{{ part.text }}</b><template v-else>{{ part.text }}</template></template></p>
      <div class="bar tall" role="img" :aria-label="barLabel(model.secs)">
        <i v-for="k in KINDS3.filter((k) => model!.secs[k] > 0)" :key="k" :class="KIND_CLASS[k]" :style="{ flex: `${model.secs[k]} 0 0` }" :title="`${KIND_LABEL[k]} · ${fmtSec(model.secs[k])}`" />
      </div>
      <div class="split">
        <div><span><i class="sw kw" />Travail</span><b class="num">{{ fmtSec(model.secs.work) }}</b><span class="sub">agents, tests, runs</span></div>
        <div><span><i class="sw kd" />Attente du Directeur</span><b class="num">{{ fmtSec(model.secs.wait) }}</b><span class="sub">{{ model.waitSub }}</span></div>
        <div><span><i class="sw ks" />Système</span><b class="num">{{ fmtSec(model.secs.system) }}</b><span class="sub">{{ model.systemSub }}</span></div>
      </div>
      <ul v-if="model.chips.length" class="chips" aria-label="Signaux de friction">
        <li v-for="c in model.chips" :key="c.kind" class="tag" :data-tone="c.tone"><UIcon :name="c.icon" class="size-3.5" />{{ c.text }}</li>
      </ul>
    </section>

    <section v-if="model.phases.length">
      <p class="sec-t">Frise des phases · largeur = durée</p>
      <ol class="tl">
        <li v-for="p in model.phases" :key="p.key" class="ph" :class="{ fric: p.fric }" :style="{ '--tint': p.tint }">
          <span class="node" />
          <h3>
            <button type="button" class="hd" :aria-expanded="isOpen(p)" @click="toggle(p)">
              <span class="nm">{{ p.label }}</span><span class="d num">{{ p.duration }}</span><span class="w num">{{ p.window }}</span><span v-if="p.cost" class="c num">{{ p.cost }}</span>
            </button>
          </h3>
          <div class="barrow"><div class="bar" :style="{ width: `${p.width}%` }" role="img" :aria-label="barLabel(p.secs)">
            <i v-for="k in KINDS3.filter((k) => p.secs[k] > 0)" :key="k" :class="KIND_CLASS[k]" :style="{ flex: `${p.secs[k]} 0 0` }" :title="`${KIND_LABEL[k]} · ${fmtSec(p.secs[k])}`" />
          </div></div>
          <div class="mini"><span v-for="k in KINDS3.filter((k) => p.secs[k] > 0)" :key="k"><i class="sw" :class="KIND_CLASS[k]" />{{ KIND_LABEL[k] }} {{ fmtSec(p.secs[k]) }}</span></div>
          <ol v-if="isOpen(p) && p.rows.length" class="steps">
            <li v-for="r in p.rows" :key="r.key" class="st" :class="{ fr: r.fric || r.refusal, rf: r.refusal, conv: r.conv }">
              <span class="t num">{{ r.time }}</span>
              <UIcon :name="r.icon" class="size-4" :class="ROW_ICON_CLASS(r)" />
              <span class="txt">{{ r.text }}<small v-if="r.small">{{ r.small }}</small></span>
              <span v-if="r.chip" class="dchip num" :class="`c-${r.chip.kind}`">{{ r.chip.text }}</span><span v-else />
              <span class="co num">{{ r.cost }}</span>
            </li>
          </ol>
          <p v-else-if="p.compact" class="compact"><UIcon name="i-lucide-bot" class="size-4" /><span>{{ p.compact }}</span><button v-if="p.rows.length" type="button" class="more" @click="toggle(p)">{{ fmtLines(p.rows.length) }}<UIcon name="i-lucide-chevron-right" class="size-3.5" /></button></p>
          <button v-else-if="p.rows.length" type="button" class="more solo" @click="toggle(p)">{{ fmtLines(p.rows.length) }}<UIcon name="i-lucide-chevron-right" class="size-3.5" /></button>
        </li>
      </ol>
    </section>
  </div>
  <div v-else class="jr">
    <p v-if="focus" class="filter"><UIcon name="i-lucide-filter" class="size-3.5" />Filtré : {{ stepLabel(focus) }}</p>
    <ol v-if="groups.length" class="groups">
      <li v-for="(g, gi) in groups" :key="g.step + gi" class="group">
        <h3><span class="pip" :style="{ background: stepTint(g.step) }" />{{ stepLabel(g.step) }}</h3>
        <ol class="list">
          <li v-for="e in g.items" :key="e.id" class="ev" :data-kind="e.kind">
            <UIcon :name="ICONS[e.kind]" class="size-4 ic" :aria-label="KINDS[e.kind]" role="img" />
            <p class="text">{{ e.text }}</p>
            <span class="who">{{ e.who }}</span>
            <time class="when num">{{ ago(e.atMin) }}</time>
          </li>
        </ol>
      </li>
    </ol>
    <div v-else class="empty">
      <UIcon name="i-lucide-scroll-text" class="size-6" />
      <p><b>{{ focus ? `Rien dans l'étape « ${stepLabel(focus)} »` : "Journal vide" }}</b></p>
      <p>{{ focus ? "Aucun événement n'y est encore consigné." : "Les événements de la carte s'inscriront ici au fil du travail." }}</p>
    </div>
  </div>
</template>

<style scoped>
.jr { display: flex; flex-direction: column; gap: 14px; max-width: 78ch; }
.filter { margin: 0; display: inline-flex; align-items: center; gap: 6px; align-self: flex-start; padding: 3px 10px; border: 1px solid var(--sk-line2); border-radius: 99px; font-size: 12.5px; color: var(--sk-ink2); }
.groups, .list { margin: 0; padding: 0; list-style: none; }
.groups { display: flex; flex-direction: column; gap: 28px; }
h3 { margin: 0 0 6px; display: flex; align-items: center; gap: 8px; font-size: 13px; font-weight: 600; color: var(--sk-ink); padding-bottom: 6px; border-bottom: 1px solid var(--sk-line); }
.pip { width: 10px; height: 10px; border-radius: 99px; border: 1px solid var(--sk-line2); }
.ev { display: grid; grid-template-columns: 20px 1fr auto; gap: 2px 12px; padding: 9px 0; border-bottom: 1px solid color-mix(in oklab, var(--sk-line) 60%, transparent); }
.ic { grid-row: 1 / 3; margin-top: 2px; color: var(--sk-ink3); }
.ev[data-kind="verdict"] .ic, .ev[data-kind="question"] .ic { color: var(--sk-human); }
.text { grid-column: 2; grid-row: 1; margin: 0; font-size: 14px; line-height: 1.45; text-wrap: pretty; }
.who { grid-column: 2; grid-row: 2; font-size: 12px; color: var(--sk-ink3); }
.when { grid-column: 3; grid-row: 1; font-size: 12px; color: var(--sk-ink3); white-space: nowrap; }
.empty { display: flex; flex-direction: column; align-items: flex-start; gap: 6px; padding: 28px 0; color: var(--sk-ink3); }
.empty p { margin: 0; font-size: 13.5px; } .empty b { color: var(--sk-ink2); }

/* Frise des phases (carte orchestrée). Les trois temps : travail plein, attente du Directeur hachurée, système pointillé. */
.tl3 { max-width: none; gap: 22px; }
.tl3 { --k-w: var(--sk-accent); --k-d: var(--sk-human); --k-s: var(--sk-ink3); }
.kw { background: var(--k-w); }
.kd { background: repeating-linear-gradient(135deg, var(--k-d) 0 2.5px, var(--sk-human-bg) 2.5px 5px); }
.ks { background: radial-gradient(circle, var(--k-s) 1.1px, transparent 1.4px) 0 0 / 4.5px 4.5px, var(--sk-surface); box-shadow: inset 0 0 0 1px var(--sk-line2); }
.bar { display: flex; gap: 1px; height: 10px; border-radius: 2px; overflow: hidden; min-width: 0; max-width: 100%; }
.bar.tall { height: 16px; }
.bar i { display: block; min-width: 2px; }
.sw { display: inline-block; width: 12px; height: 10px; border-radius: 2px; vertical-align: -1px; margin-right: 5px; }
.sec-t { margin: 0 0 8px; font-size: 11px; font-weight: 600; letter-spacing: .1em; text-transform: uppercase; color: var(--sk-ink3); }
.quick { background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius, 3px); padding: 14px 16px; display: flex; flex-direction: column; gap: 12px; min-width: 0; }
.quick .sec-t { margin: 0; }
.big { margin: 0; font-size: 16px; line-height: 1.4; text-wrap: pretty; }
.big b { font-weight: 600; }
.split { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px 16px; }
.split div { font-size: 12.5px; color: var(--sk-ink2); display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.split b { font-size: 19px; color: var(--sk-ink); font-weight: 600; }
.split .sub { font-size: 11.5px; }
.chips { margin: 0; padding: 0; list-style: none; display: flex; flex-wrap: wrap; gap: 6px; }
.tag { display: inline-flex; align-items: center; gap: 4px; font-size: 11.5px; padding: 0 7px; border-radius: 99px; line-height: 18px; background: var(--sk-sunk); color: var(--sk-ink2); max-width: 100%; }
.tag[data-tone="bad"] { background: var(--st-rejected); color: var(--sk-bad); font-weight: 600; }
.tag[data-tone="warn"] { background: var(--sk-human-bg); color: var(--sk-human); font-weight: 600; }
.tl { list-style: none; margin: 0; padding: 0; position: relative; }
.tl::before { content: ""; position: absolute; left: 9px; top: 8px; bottom: 8px; width: 2px; background: var(--sk-line); }
.ph { position: relative; padding: 0 0 22px 34px; min-width: 0; }
.ph .node { position: absolute; left: 0; top: 3px; width: 20px; height: 20px; border-radius: 50%; border: 2px solid var(--sk-ink); background: var(--tint); }
.ph.fric .node { border-color: var(--sk-bad); }
.ph h3 { margin: 0; padding: 0; border: 0; display: block; }
.hd { all: unset; box-sizing: border-box; cursor: pointer; width: 100%; display: flex; align-items: baseline; flex-wrap: wrap; gap: 2px 10px; font-size: 16px; font-weight: 600; color: var(--sk-ink); border-radius: 3px; }
.hd:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
.hd .d { font-size: 15px; }
.hd .w { font-size: 12.5px; font-weight: 500; color: var(--sk-ink3); }
.hd .c { margin-left: auto; font-size: 12.5px; font-weight: 500; color: var(--sk-ink2); }
.barrow { margin: 7px 0 4px; }
.mini { font-size: 12px; color: var(--sk-ink2); display: flex; flex-wrap: wrap; gap: 2px 14px; }
.steps { list-style: none; margin: 8px 0 0; padding: 0; border-top: 1px solid var(--sk-line); }
.st { display: grid; grid-template-columns: 42px 16px minmax(0, 1fr) auto 54px; gap: 1px 8px; align-items: start; padding: 6px 6px 6px 8px; border-bottom: 1px solid color-mix(in oklab, var(--sk-line) 55%, transparent); border-left: 3px solid transparent; font-size: 13px; }
.st .t { font-size: 11.5px; color: var(--sk-ink3); padding-top: 2px; }
.st .txt { line-height: 1.35; overflow-wrap: anywhere; }
.st .txt small { display: block; color: var(--sk-ink3); font-size: 11.5px; margin-top: 1px; }
.st .co { font-size: 11.5px; color: var(--sk-ink3); text-align: right; padding-top: 2px; }
.st.fr { border-left-color: var(--sk-warn); background: color-mix(in oklab, var(--sk-human-bg) 30%, transparent); }
.st.fr.rf { border-left-color: var(--sk-bad); background: color-mix(in oklab, var(--st-rejected) 45%, transparent); }
.st.conv .txt { color: var(--sk-ink2); font-style: italic; }
.ic-w { color: var(--k-w); } .ic-d { color: var(--sk-human); } .ic-s { color: var(--sk-ink3); } .ic-bad { color: var(--sk-bad); } .ic-o { color: var(--sk-ink2); }
.dchip { display: inline-block; padding: 0 7px; border-radius: 99px; font-size: 11.5px; line-height: 18px; white-space: nowrap; border: 1px solid var(--sk-line2); background: var(--sk-raised); color: var(--sk-ink); }
.dchip.c-work { border-color: color-mix(in oklab, var(--k-w) 60%, var(--sk-line)); color: var(--k-w); }
.dchip.c-wait { border-color: var(--k-d); color: var(--sk-human); background: var(--sk-human-bg); font-weight: 600; }
.dchip.c-system { border-style: dashed; color: var(--sk-ink2); background: var(--sk-surface); }
.compact { margin: 8px 0 0; padding: 8px 10px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius, 3px); background: var(--sk-raised); font-size: 12.5px; line-height: 1.5; color: var(--sk-ink2); display: flex; gap: 8px; align-items: flex-start; min-width: 0; }
.compact :deep(svg) { margin-top: 3px; flex: none; }
.compact span { min-width: 0; overflow-wrap: anywhere; }
.more { all: unset; box-sizing: border-box; cursor: pointer; margin-left: auto; white-space: nowrap; color: var(--sk-accent); font-size: 12px; display: inline-flex; align-items: center; gap: 2px; }
.more:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
.more.solo { margin: 6px 0 0; }
@media (max-width: 760px) {
  .split { gap: 6px; }
  .split b { font-size: 16px; }
  .split .sub { display: none; }
  .st { grid-template-columns: 38px 16px minmax(0, 1fr) auto; }
  .st .co { display: none; }
  .ph { padding-left: 30px; }
  .hd .c { margin-left: 0; }
}
</style>
