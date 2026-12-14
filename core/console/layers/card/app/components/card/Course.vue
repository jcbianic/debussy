<script setup lang="ts">
// A card's course as a frieze, in the left column, all unfolded: a line per stage (its name, its status, the state it waits in when it holds several), per decision (a diamond, tinted when it
// awaits the Director, a tick and the option once taken) with its pieces under it, per piece (its name, its version and time, then what it is: awaiting the verdict, decided, expected, optional);
// the pieces to answer sit under « Interactif » just before their decision; the result stage is one block with its decision (its line says the decision's state; under it the piece judged, the Diff, the Metrics, its pieces, the group to answer),
// the Échange heads it, above « À toi » (its own one-tab list, with a link to the handler's session, a sibling of the button; in focus the bar draws it instead), and the foot, « Observabilité », holds the Journal and the Timeline. What is to come is dotted. A click asks for the
// view of a line (its address `?vue=`); a piece new (`fresh`: its version was not shown yet) has a full mark, a piece read a hollow one; the head slot is « À toi » (`ForYou`), and the Diff line's slot, `diff-tally`, is the region that counts its files (`CardDiffTallyRegion`, which lives in the button: nothing to press); the course itself is drawn from the shape its type gives (`cycle.course`), the frieze only orders it (`cardCourseRows`).
import type { CardDetail } from "../../utils/cards";

const props = withDefaults(defineProps<{ detail: Pick<CardDetail, "course" | "groups" | "demands" | "measure" | "journal" | "handler"> & Partial<Pick<CardDetail, "contract">>; active: string; fresh?: readonly string[] }>(), { fresh: () => [] });
const emit = defineEmits<{ select: [tab: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const { shortTime } = useFormat();
const rows = computed(() => cardCourseRows(props.detail));
/** The line in the tab order: the open one, else the first (the Échange, which heads the frieze, is a stop of its own). */
const tabbable = computed(() => { const tabs = rows.value.flatMap((r) => (r.kind === "piece" || r.kind === "tool" ? [r.tab] : [])); return tabs.includes(props.active) ? props.active : tabs[0]; });
/** ↑ and ↓ move along the list, the focus alone: the list's own keys, not the page's. */
function onKey(e: KeyboardEvent) {
  if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
  const lines = [...(e.currentTarget as HTMLElement).querySelectorAll<HTMLElement>("[role=tab]")];
  const at = lines.indexOf(document.activeElement as HTMLElement);
  const to = lines[at < 0 ? 0 : at + (e.key === "ArrowDown" ? 1 : -1)];
  e.preventDefault();
  e.stopPropagation();
  to?.focus();
}
const STATUS = { current: tk("card.course.current"), visited: tk("card.course.visited"), never: tk("card.course.never") };
const SECTION = { interactive: tk("card.course.interactive"), undeclared: tk("card.course.undeclared"), observability: tk("card.course.observability") };
/** What a piece's button is called: its name, then its state in words (never the mark's colour alone), then the Director's demand on it. */
const pieceName = (r: { tab: string; label: string; state: keyof typeof PIECE }) => [r.label, tongue.value.label(PIECE[r.state]), cardDemandMark(props.detail.demands, r.tab, tongue.value)].filter(Boolean).join(", ");
const PIECE = { awaits: tk("card.frieze.awaits"), decided: tk("card.frieze.decided"), expected: tk("card.frieze.expected"), optional: tk("card.frieze.optional"), deposited: tk("card.frieze.deposited") };
const TOOLS: Record<string, { icon: string; label: MessageKey }> = {
  [CARD_DIFF_TAB]: { icon: "i-lucide-git-compare", label: tk("card.tabs.diff") }, [CARD_METRICS_TAB]: { icon: "i-lucide-chart-no-axes-column", label: tk("card.tabs.metrics") },
  [CARD_CONTRACT_TAB]: { icon: "i-lucide-list-checks", label: tk("card.tabs.contract") },
  [CARD_JOURNAL_TAB]: { icon: "i-lucide-scroll-text", label: tk("card.tabs.journal") }, [CARD_TIMELINE_TAB]: { icon: "i-lucide-chart-gantt", label: tk("card.tabs.timeline") },
};
/** What a tool says at its right: the lines of the Journal, the metrics measured. */
const count = (tab: string) => (tab === CARD_JOURNAL_TAB ? props.detail.journal.length : tab === CARD_METRICS_TAB ? props.detail.measure?.rows.length ?? null : tab === CARD_CONTRACT_TAB ? props.detail.contract?.criteria ?? null : null);
</script>

<template>
  <nav class="card-course" :aria-label="t('card.course.label')" data-test="card-course">
    <div class="card-course__talk" role="tablist" :aria-label="t('card.tabs.talkTitle')">
      <button :id="`card-tab-${CARD_TALK_TAB}`" type="button" role="tab" class="card-line" :aria-selected="active === CARD_TALK_TAB" tabindex="0" :title="t('card.tabs.talkTitle')" :data-test="`card-tab-${CARD_TALK_TAB}`" @click="emit('select', CARD_TALK_TAB)">
        <UIcon name="i-lucide-messages-square" /><span class="card-line__name">{{ t("card.tabs.talk") }}</span>
      </button>
      <SessionLink v-if="detail.handler" :session="detail.handler" class="card-course__session" data-test="card-course-session" />
      <small v-else class="card-course__session" data-test="card-course-no-session">{{ t("card.course.noSession") }}</small>
    </div>
    <div v-if="$slots.head" class="card-course__head"><slot name="head" /></div>
    <ul role="tablist" aria-orientation="vertical" @keydown="onKey">
      <template v-for="r in rows" :key="r.key">
        <li v-if="r.kind === 'heading'" :id="`card-course-${r.section}`" class="card-course__title" role="presentation" :data-row="r.key" :data-future="r.future || undefined" :data-test="`card-course-${r.section}`">{{ tongue.label(SECTION[r.section]) }}</li>
        <li v-else-if="r.kind === 'stage'" class="card-stage" role="presentation" :data-row="r.key" :data-status="r.status" :data-verdict="r.decision?.status" :data-future="r.future || undefined" :data-test="`card-stage-${r.stage || 'off'}`">
          <i aria-hidden="true" />
          <b>{{ r.label }}</b><span> · {{ tongue.label(STATUS[r.status]) }}</span><span v-if="r.waiting"> · {{ r.waiting }}</span>
          <span v-if="r.decision"> · </span>
          <small v-if="r.decision" :data-status="r.decision.status" :data-test="`card-frieze-${r.decision.decision}`">
            <template v-if="r.decision.status === 'awaited'">{{ t("card.frieze.awaitsDecision") }}</template>
            <template v-else-if="r.decision.status === 'taken'"><UIcon name="i-lucide-check" data-test="card-frieze-tick" />{{ r.decision.option }}</template>
            <template v-else>{{ t("card.frieze.upcoming") }}</template>
          </small>
        </li>
        <li v-else-if="r.kind === 'decision'" class="card-frieze-decision" role="presentation" :data-row="r.key" :data-status="r.status" :data-future="r.future || undefined" :data-test="`card-frieze-${r.decision}`">
          <i aria-hidden="true" />
          <b>{{ r.label }}</b>
          <small v-if="r.status === 'awaited'">{{ t("card.frieze.awaitsDecision") }}</small>
          <small v-else-if="r.status === 'taken'"><UIcon name="i-lucide-check" data-test="card-frieze-tick" />{{ r.option }}</small>
          <small v-else>{{ t("card.frieze.upcoming") }}</small>
        </li>
        <li v-else role="presentation" :data-row="r.key" :data-future="r.future || undefined">
          <button
            :id="`card-tab-${r.tab}`" type="button" role="tab" class="card-line" :class="{ 'card-line--foot': r.kind === 'tool' && r.foot }" :aria-selected="active === r.tab" :aria-label="r.kind === 'piece' ? pieceName(r) : undefined" :aria-describedby="r.section ? `card-course-${r.section}` : undefined" :tabindex="tabbable === r.tab ? 0 : -1" :data-test="`card-tab-${r.tab}`" @click="emit('select', r.tab)"
          >
            <template v-if="r.kind === 'tool'">
              <UIcon :name="TOOLS[r.tab]!.icon" /><span class="card-line__name">{{ tongue.label(TOOLS[r.tab]!.label) }}</span>
              <slot v-if="r.tab === CARD_DIFF_TAB" name="diff-tally" />
              <span v-if="count(r.tab) != null" class="card-line__meta num">{{ count(r.tab) }}</span>
            </template>
            <template v-else>
              <i class="card-line__mark" :data-state="r.state" :data-seen="r.version ? (fresh.includes(r.tab) ? 'new' : 'read') : undefined" aria-hidden="true" />
              <span class="card-line__name">{{ r.label }}<span v-if="cardDemandMark(detail.demands, r.tab, tongue)" class="card-tab__ask" role="img" :aria-label="cardDemandMark(detail.demands, r.tab, tongue)" :title="cardDemandMark(detail.demands, r.tab, tongue)" :data-missing="detail.demands.some((d) => d.type === r.tab && d.missing) || undefined"><UIcon name="i-lucide-hand-helping" /></span></span>
              <span v-if="r.version" class="card-line__meta num">
                <span v-if="r.form === 'questionnaire'" :data-test="`card-tab-count-${r.tab}`">{{ r.answered }}</span>
                <template v-else>{{ `v${r.version}` }}<span v-if="r.at"> · {{ shortTime(r.at) }}</span></template>
              </span>
              <span v-if="r.state !== 'deposited'" class="card-line__tag" :data-state="r.state">{{ tongue.label(PIECE[r.state]) }}</span>
            </template>
          </button>
        </li>
      </template>
    </ul>
  </nav>
</template>
