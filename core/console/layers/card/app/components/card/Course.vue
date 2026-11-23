<script setup lang="ts">
// A card's course: a segment per stage (cut by the decisions of its type, `cycle.course`), as wide as it has states, with the time spent in it;
// in each, a dot per state, the one the card is at named (unless it is alone in its stage, whose label says it). A click puts a state forward (`focus`: the journal shows what was written
// there), a second one takes it back.
import type { CardStage } from "../../utils/cards";

defineProps<{ course: readonly CardStage[]; focus: string | null }>();
const { t } = useI18n();
const tongue = useTongue();
const STATUS = { current: tk("card.course.current"), visited: tk("card.course.visited"), never: tk("card.course.never") };
const emit = defineEmits<{ focus: [state: string | null] }>();
</script>

<template>
  <nav class="card-course page-dock" :aria-label="t('card.course.label')" data-test="card-course">
    <section v-for="g in course" :key="g.stage" class="card-course__stage" :data-status="g.status" :style="{ flexGrow: g.steps.length }" :data-test="`card-stage-${g.stage || 'off'}`">
      <header><b>{{ g.label }}</b><span class="num">{{ cardStageText(g, tongue) }}</span></header>
      <ul>
        <li v-for="s in g.steps" :key="s.state">
          <button
            type="button" class="card-course__step" :data-status="s.status" :aria-pressed="focus === s.state" :aria-label="t('card.course.step', { label: s.label, status: tongue.label(STATUS[s.status]) })" :title="`${s.label} · ${cardStepText(s, tongue)}`"
            :aria-current="s.status === 'current' ? 'step' : undefined" :data-test="`card-step-${s.state}`" @click="emit('focus', focus === s.state ? null : s.state)"
          >
            <i aria-hidden="true" /><span v-if="s.status === 'current' && g.steps.length > 1">{{ s.label }}</span>
          </button>
        </li>
      </ul>
    </section>
  </nav>
</template>
