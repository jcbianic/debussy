<script setup lang="ts">
// The card's progress in one line: a dash per state, a diamond per decision, the state's own name. A click unfolds the durations and the passages.
import type { CardProgress, CardProgressDecision } from "../../utils/cardCourse.ts";

const props = defineProps<{ progress: CardProgress }>();
const { t } = useI18n();
const tongue = useTongue();
const { lasting } = useFormat();
const open = ref(false);
const STATUS = { awaited: tk("card.progress.awaited"), held: tk("card.progress.held"), upcoming: tk("card.progress.upcoming") };
const verdict = (d: CardProgressDecision) => (d.status === "taken" ? d.option : tongue.value.label(STATUS[d.status]));
const title = (s: CardProgress["steps"][number]) => (s.kind === "decision" ? t("card.pieces.verdict", { label: s.label, option: verdict(s) }) : s.seconds > 0 ? `${s.label} · ${lasting(s.seconds)}` : s.label);
const said = computed(() => (props.progress.ended ? cardOutcomeText(props.progress.ended, tongue.value) : ""));
</script>

<template>
  <section v-if="progress.current" class="card-prog" :data-ended="progress.ended || undefined" :aria-label="t('card.progress.label')" data-test="card-course-progress">
    <div class="card-prog__ticks" aria-hidden="true">
      <i v-for="s in progress.steps" :key="s.key" :data-s="s.status" :data-decision="s.kind === 'decision' || undefined" :title="title(s)" />
    </div>
    <button type="button" class="card-prog__now" :aria-expanded="open" data-test="card-progress-now" @click="open = !open">
      <b>{{ progress.current.label }}</b>
      <span v-if="said" class="sr-only">{{ said }}</span>
      <span v-if="progress.current.visits > 1" class="card-prog__again num" :title="t('card.progress.visits', { n: progress.current.visits })">×{{ progress.current.visits }}</span>
      <span v-if="!progress.ended" class="card-prog__rank num">{{ progress.rank }}/{{ progress.total }}</span>
      <UIcon name="i-lucide-chevron-down" aria-hidden="true" />
    </button>
    <ul v-if="open" class="card-prog__steps" data-test="card-progress-steps">
      <template v-for="s in progress.steps" :key="s.key">
        <li v-if="s.kind === 'decision'" data-decision :data-s="s.status"><i aria-hidden="true" /><span>{{ s.label }}</span><span class="card-prog__end num">{{ verdict(s) }}</span></li>
        <li v-else :data-s="s.status"><i aria-hidden="true" /><span>{{ s.label }}</span><span v-if="s.visits > 1" class="card-prog__again num" :title="t('card.progress.visits', { n: s.visits })">×{{ s.visits }}</span><span v-if="s.seconds > 0" class="card-prog__end num">{{ lasting(s.seconds) }}</span></li>
      </template>
    </ul>
  </section>
</template>
