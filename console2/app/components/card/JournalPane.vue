<script setup lang="ts">
import type { CardDetail, JournalEvent, StepId } from "~/data/types";
const props = defineProps<{ detail: CardDetail; focus: StepId | null }>();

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
</script>

<template>
  <div class="jr">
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
</style>
