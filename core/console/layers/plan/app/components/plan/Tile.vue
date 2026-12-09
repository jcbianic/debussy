<script setup lang="ts">
// An intake on the road: its title, where it comes from (an issue's number, else its board) and its sorting, draggable to another horizon
// and, for the keyboard and the touch screen, a choice of horizon; a ready one offers « Armer ». An armed one is read-only: it says where its
// card is (its phase, its state, its sub-cards) and moves nowhere. Presenter: it emits where the Director wants it, or the arming.
import type { PlanIntake } from "../../utils/plan";

const props = defineProps<{ intake: PlanIntake; horizons: { key: string; label: string }[]; horizon: string; candidates?: { key: string; title: string }[] }>();   // `candidates`: the intakes it may be made to wait for
const emit = defineEmits<{ place: [key: string, horizon: string]; arm: [key: string]; block: [key: string, by: string[]] }>();
const tongue = useTongue();
const { t } = useI18n();
const armed = computed(() => props.intake.card !== null || props.intake.progress != null);
const blocked = computed(() => props.intake.blocked === true);
const word = computed(() => planTriageWord(props.intake.triage, blocked.value));
const phase = computed(() => props.intake.progress ? planPhaseWord(props.intake.progress.phase) : null);
const issue = computed(() => /#(\d+)$/.exec(props.intake.source)?.[0] ?? "");
const choose = (e: Event) => emit("place", props.intake.key, (e.target as HTMLSelectElement).value);
const drag = (e: DragEvent) => e.dataTransfer?.setData("text/plain", props.intake.key);
</script>

<template>
  <article class="plan-tile" :draggable="!armed" :data-triage="intake.triage" :data-armed="armed" data-test="plan-tile" :data-tile="intake.key" @dragstart="drag">
    <span class="plan-tile__title">{{ intake.title }}</span>
    <span class="plan-tile__meta">
      <span v-if="issue">{{ issue }}</span>
      <span v-if="intake.board">{{ intake.board }}</span>
      <span v-if="intake.addressee" class="plan-tile__addressee" data-test="plan-tile-addressee">→ {{ intake.addressee }}</span>
      <span v-if="!armed && word" class="plan-badge" :data-triage="blocked ? 'blocked' : intake.triage">{{ tongue.label(word) }}</span>
    </span>
    <span v-if="intake.progress" class="plan-tile__progress" :data-phase="intake.progress.phase" data-test="plan-tile-progress">
      <span v-if="phase" class="plan-badge">{{ tongue.label(phase) }}</span>
      <span>{{ intake.progress.state }}</span>
      <span v-if="intake.progress.sub_total">{{ t("plan.subs", { done: intake.progress.sub_done, total: intake.progress.sub_total }) }}</span>
    </span>
    <PlanBlockers v-if="!armed && (intake.blockers?.length || candidates)" :blockers="intake.blockers ?? []" :candidates="candidates" @change="(by: string[]) => emit('block', intake.key, by)" />
    <template v-if="!armed">
      <select v-if="horizons.length" class="plan-select plan-tile__horizon" :aria-label="t('plan.road.move')" :value="horizon" data-test="plan-tile-horizon" @change="choose">
        <option v-for="h in horizons" :key="h.key" :value="h.key">{{ h.label }}</option>
      </select>
      <UButton v-if="intake.triage === 'ready' && !blocked" class="plan-tile__arm" size="xs" icon="i-lucide-play" :label="t('plan.arm.action')" data-test="plan-tile-arm" @click="emit('arm', intake.key)" />
    </template>
  </article>
</template>
