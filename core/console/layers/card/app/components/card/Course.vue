<script setup lang="ts">
// A card's course as a rail, in the left column, in focus as out of it (523): a line per stage and a diamond per decision, nothing else. The first line of a stage says its name and its time, the second its status
// (or the end of the card, on the stage it is in), the state it waits in when it holds several, and « ×n » for a state visited more than once (said in words for a reader). A decision is tinted when it awaits the Director,
// a tick and its option once taken, dotted to come. What is to come is dotted. The pieces and the tools are the bar's (CardArtifactBar); the head slot is « À toi » (`ForYou`); the rail is drawn from the shape its type gives (`cycle.course`),
// which `cardCourseRail` only orders.
import type { CardDetail } from "../../utils/cards";

const props = defineProps<{ detail: Pick<CardDetail, "course" | "outcome"> }>();
const { t } = useI18n();
const tongue = useTongue();
const { lasting } = useFormat();
const rows = computed(() => cardCourseRail(props.detail));
const STATUS = { current: tk("card.course.current"), visited: tk("card.course.visited"), never: tk("card.course.never") };
</script>

<template>
  <nav class="card-course" :aria-label="t('card.course.label')" data-test="card-course">
    <div v-if="$slots.head" class="card-course__head"><slot name="head" /></div>
    <ul>
      <template v-for="r in rows" :key="r.key">
        <li v-if="r.kind === 'stage'" class="card-stage" :data-row="r.key" :data-status="r.status" :data-ended="r.ended || undefined" :data-future="r.status === 'never' || undefined" :data-test="`card-stage-${r.stage || 'off'}`">
          <i aria-hidden="true" />
          <span class="card-stage__first"><b>{{ r.label }}</b> <span v-if="r.seconds > 0" class="card-stage__time num">{{ lasting(r.seconds) }}</span></span>
          <span class="card-stage__second">
            <span>{{ r.ended ? cardOutcomeText(r.ended, tongue) : tongue.label(STATUS[r.status]) }}</span><span v-if="r.waiting"> · {{ r.waiting }}</span>
            <template v-for="a in r.again" :key="a.label"> · <span class="card-stage__again" aria-hidden="true">{{ a.label }} ×{{ a.visits }}</span><span class="sr-only">{{ t("card.course.again", { label: a.label, n: a.visits }) }}</span></template>
          </span>
        </li>
        <li v-else class="card-frieze-decision" :data-row="r.key" :data-status="r.status" :data-future="r.status === 'upcoming' || undefined" :data-test="`card-frieze-${r.decision}`">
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
