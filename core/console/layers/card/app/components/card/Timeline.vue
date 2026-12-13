<script setup lang="ts">
// A card's journal told as time, as the V4 drew it: where its time went (a sentence, a bar in three parts — work, the Director's wait,
// the system —, each part's length, its friction), then the frieze of the states it went through, a bar each as long as its time,
// unfolded into what happened there (the lines of its journal, the runs of its sessions, the Director's waits, its jobs of the queue), each
// row with its time, its length and its cost (a job: its wait in line and its execution, two cells, never added). A phase is unfolded at first when it is the card's last or it met friction; a click folds it or unfolds it.
// Presenter: the brick computed every number.
import type { CardPhase, CardSplit, CardTimelineView } from "../../utils/cardTimeline";
import type { MessageKey } from "../../../../../app/utils/i18n";
const { zone, hour, lasting } = useFormat();
const { t } = useI18n();
const tongue = useTongue();
const say = (key: MessageKey) => tongue.value.label(key);

const props = withDefaults(defineProps<{ timeline: CardTimelineView; outcome?: string }>(), { outcome: "" });
const summary = computed(() => cardTimelineSummary(props.timeline, props.outcome, tongue.value));
const waitHint = computed(() => cardWaitHint(props.timeline, tongue.value));
const chips = computed(() => cardFrictionChips(props.timeline, tongue.value));
const longest = computed(() => Math.max(0, ...props.timeline.phases.filter((p) => !p.after).map((p) => p.total_s)));
const toggled = ref<Record<number, boolean>>({});
const unfolded = (p: CardPhase, i: number) => toggled.value[i] ?? cardPhaseUnfolded(p, i === props.timeline.phases.length - 1);
const toggle = (p: CardPhase, i: number) => { toggled.value = { ...toggled.value, [i]: !unfolded(p, i) }; };
const parts = (x: CardSplit) => CARD_PARTS.filter((p) => x[p.key] > 0);
const said = (x: CardSplit) => parts(x).map((p) => `${say(p.label)} ${lasting(x[p.key])}`).join(", ");
</script>

<template>
  <section class="timeline" data-test="card-timeline">
    <div class="timeline__quick">
      <p class="timeline__title">{{ t("card.timeline.title") }}</p>
      <p class="timeline__summary" data-test="card-timeline-summary"><template v-for="(part, i) in summary" :key="i"><b v-if="part.bold" class="num">{{ part.text }}</b><template v-else>{{ part.text }}</template></template></p>
      <div class="timeline__bar timeline__bar--tall" role="img" :aria-label="said(timeline.split)">
        <i v-for="p in parts(timeline.split)" :key="p.key" :data-part="p.key" :style="{ flex: `${timeline.split[p.key]} 0 0` }" :title="`${say(p.label)} · ${lasting(timeline.split[p.key])}`" />
      </div>
      <div class="timeline__split">
        <div v-for="p in CARD_PARTS" :key="p.key" :data-test="`card-timeline-${p.key}`">
          <span><i class="timeline__swatch" :data-part="p.key" />{{ say(p.label) }}</span>
          <b class="num">{{ lasting(timeline.split[p.key]) }}</b>
          <small>{{ cardSplitPct(timeline.split)[p.key] }} % · {{ p.key === "wait_s" && waitHint ? waitHint : say(p.hint) }}</small>
        </div>
      </div>
      <ul v-if="chips.length" class="timeline__chips" :aria-label="t('card.timeline.frictions')" data-test="card-friction">
        <li v-for="c in chips" :key="c.kind" :data-tone="c.tone"><UIcon :name="c.icon" class="icon-s" />{{ c.text }}</li>
      </ul>
    </div>
    <template v-if="timeline.phases.length">
      <p class="timeline__title">{{ t("card.timeline.phases") }}</p>
      <ol class="timeline__phases">
        <template v-for="(p, i) in timeline.phases" :key="i">
        <li v-if="p.after && !timeline.phases[i - 1]?.after" class="timeline__title" data-test="card-after-title">{{ outcome === "failure" ? t("card.timeline.afterClosedTitle") : t("card.timeline.afterTitle") }}</li>
        <li class="timeline__phase" :data-open="p.open || undefined" :data-friction="p.rows.some((r) => r.friction) || undefined" data-test="card-phase">
          <span class="timeline__node" aria-hidden="true" />
          <button type="button" class="timeline__head" :aria-expanded="unfolded(p, i)" @click="toggle(p, i)">
            <b>{{ cardPhaseLabel(p, tongue) }}</b><span class="num">{{ lasting(p.total_s) }}</span>
            <small class="num">{{ cardPhaseWindow(p, zone, tongue) }}</small><small v-if="p.cost_usd" class="num">{{ usd(p.cost_usd) }}</small>
            <small v-if="p.by_name">{{ t("card.timeline.by", { name: p.by_name }) }}</small>
          </button>
          <div class="timeline__bar" :style="{ width: `${cardPhaseWidth(p.total_s, longest)}%` }" role="img" :aria-label="said(p.split)">
            <i v-for="x in parts(p.split)" :key="x.key" :data-part="x.key" :style="{ flex: `${p.split[x.key]} 0 0` }" :title="`${say(x.label)} · ${lasting(p.split[x.key])}`" />
          </div>
          <p class="timeline__mini" data-test="card-phase-split"><span v-for="x in parts(p.split)" :key="x.key"><i class="timeline__swatch" :data-part="x.key" />{{ say(x.label) }} {{ lasting(p.split[x.key]) }}</span></p>
          <ol v-if="unfolded(p, i) && p.rows.length" class="timeline__rows">
            <li v-for="(r, j) in p.rows" :key="j" :data-kind="r.kind" :data-friction="r.friction || undefined" data-test="card-row">
              <time class="num" :datetime="r.at">{{ hour(r.at) }}</time>
              <UIcon :name="cardRowIcon(r)" class="icon-s" />
              <template v-if="r.kind === 'job'">
                <span class="timeline__text timeline__job" :title="cardRowText(r, tongue)">
                  <NuxtLink :to="jobPath(r.job)" data-test="card-job-link">{{ t("card.timeline.job.label", { id: r.job }) }}</NuxtLink>
                  <code>{{ r.text }}</code><span data-test="card-job-word">{{ cardJobWord(r, tongue) }}</span>
                  <em v-if="!r.detached" :title="t('card.timeline.job.foregroundHint')" data-test="card-job-foreground">{{ t("card.timeline.job.foreground") }}</em>
                </span>
                <span class="num" :data-long="r.long_queue || undefined" :title="t('card.timeline.job.queuedCell')" data-test="card-job-queued">{{ cardJobCells(r, tongue).queued }}</span>
                <span class="num" :title="t('card.timeline.job.ranCell')" data-test="card-job-ran">{{ cardJobCells(r, tongue).ran }}</span>
              </template>
              <template v-else>
                <span class="timeline__text">{{ cardRowText(r, tongue) }}</span>
                <span class="num timeline__chip">{{ r.seconds ? lasting(r.seconds) : "" }}</span>
                <span class="num">{{ r.cost_usd ? usd(r.cost_usd) : "" }}</span>
              </template>
            </li>
          </ol>
          <button v-else-if="p.rows.length" type="button" class="timeline__more" @click="toggle(p, i)">{{ t("card.timeline.lines", { n: p.rows.length }) }}<UIcon name="i-lucide-chevron-right" class="icon-s" /></button>
        </li>
        </template>
      </ol>
    </template>
  </section>
</template>
