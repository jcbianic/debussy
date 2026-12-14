<script setup lang="ts">
// A card's course as a rail, in the left column, in focus as out of it (523): a line per stage and a diamond per decision, nothing else. The first line of a stage says its name and its time, the second its status
// (or the end of the card, on the stage it is in), the state it waits in when it holds several, and « ×n » for a state visited more than once (said in words for a reader). A decision is tinted when it awaits the Director,
// a tick and its option once taken, dotted to come. What is to come is dotted. The pieces and the tools are the bar's (CardArtifactBar); the head slot is « À toi » (`ForYou`); the rail is drawn from the shape its type gives (`cycle.course`),
// which `cardCourseRail` only orders. The stages are a vertical tablist (E2): the one chosen (`stage`) names the bar's pieces; ↑ and ↓ move the focus from stage to stage (a decision is not a tab), Enter, Space or a click choose (`stage`).
import type { CardDetail } from "../../utils/cards";

const props = defineProps<{ detail: Pick<CardDetail, "course" | "outcome">; stage?: string }>();
const emit = defineEmits<{ stage: [stage: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const { lasting } = useFormat();
const rows = computed(() => cardCourseRail(props.detail));
/** The stage in the tab order: the one chosen, else the first. */
const stop = (stage: string) => (props.stage ?? rows.value.find((r) => r.kind === "stage")?.stage) === stage;
/** What a reader hears of a stage, its row being one tab: « Plan, en cours, 7 h 05, implémentation visitée 2 fois ». */
const name = (r: Extract<(typeof rows.value)[number], { kind: "stage" }>) => [r.label, r.ended ? cardOutcomeText(r.ended, tongue.value) : tongue.value.label(STATUS[r.status]), ...(r.seconds > 0 ? [lasting(r.seconds)] : []), ...r.again.map((a) => t("card.course.again", { label: a.label, n: a.visits }))].join(", ");
/** ↑ and ↓ move the focus to the stage before or after, the focus alone. */
function onKey(e: KeyboardEvent) {
  if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
  const all = [...(e.currentTarget as HTMLElement).querySelectorAll<HTMLElement>("[role=tab]")];
  const at = all.indexOf(document.activeElement as HTMLElement);
  e.preventDefault();
  all[Math.min(all.length - 1, Math.max(0, at < 0 ? 0 : at + (e.key === "ArrowDown" ? 1 : -1)))]?.focus();
}
const STATUS = { current: tk("card.course.current"), visited: tk("card.course.visited"), never: tk("card.course.never") };
</script>

<template>
  <nav class="card-course" :aria-label="t('card.course.label')" data-test="card-course">
    <div v-if="$slots.head" class="card-course__head"><slot name="head" /></div>
    <ul role="tablist" aria-orientation="vertical" @keydown="onKey">
      <template v-for="r in rows" :key="r.key">
        <li
          v-if="r.kind === 'stage'" role="tab" class="card-stage" :aria-selected="stage === r.stage" :aria-label="name(r)" :tabindex="stop(r.stage) ? 0 : -1" :data-row="r.key" :data-status="r.status" :data-ended="r.ended || undefined" :data-future="r.status === 'never' || undefined" :data-test="`card-stage-${r.stage || 'off'}`"
          @click="emit('stage', r.stage)" @keydown.enter.prevent="emit('stage', r.stage)" @keydown.space.prevent="emit('stage', r.stage)"
        >
          <i aria-hidden="true" />
          <span class="card-stage__first"><b>{{ r.label }}</b> <span v-if="r.seconds > 0" class="card-stage__time num">{{ lasting(r.seconds) }}</span></span>
          <span class="card-stage__second">
            <span>{{ r.ended ? cardOutcomeText(r.ended, tongue) : tongue.label(STATUS[r.status]) }}</span><span v-if="r.waiting"> · {{ r.waiting }}</span>
            <template v-for="a in r.again" :key="a.label"> · <span class="card-stage__again" aria-hidden="true">{{ a.label }} ×{{ a.visits }}</span><span class="sr-only">{{ t("card.course.again", { label: a.label, n: a.visits }) }}</span></template>
          </span>
        </li>
        <li v-else role="presentation" class="card-frieze-decision" :data-row="r.key" :data-status="r.status" :data-future="r.status === 'upcoming' || undefined" :data-test="`card-frieze-${r.decision}`">
          <i aria-hidden="true" />
          <b>{{ r.label }}</b>
          <small v-if="r.status === 'awaited'">{{ t("card.frieze.awaitsDecision") }}</small>
          <small v-else-if="r.status === 'taken'"><UIcon name="i-lucide-check" data-test="card-frieze-tick" />{{ r.option }}</small>
          <small v-else>{{ t("card.frieze.upcoming") }}</small>
        </li>
      </template>
    </ul>
  </nav>
</template>
