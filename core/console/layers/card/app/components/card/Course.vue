<script setup lang="ts">
// A card's course as a rail, in the left column, in focus as out of it (523, 536): a row per stage and a diamond per decision. A stage says its name and its time on its first line, its status (or the end of the card, on the stage it is in), the state it waits in
// when it holds several, and « ×n » for a state visited more than once on its second. Under it come its pieces, a line each (a mark, the name, a tag: déposée, attendue, facultative, demandée, exigée), then its tray. A decision is tinted when it awaits
// the Director, a tick and its option once taken, dotted to come. What is to come is dotted. The head slot is « À toi » (`ForYou`); the rail is drawn from the shape its type gives (`cycle.course`), which `cardCourseRail` and `cardRailPieces` only order.
// The Director asks for a piece from its line (536): the hand (a wish, at once) on a line not deposited and not asked, the open lock (require it before its step) on a line asked; the tray offers, in icons, the types the stage places and the card holds no shelf for.
// The page acts: this emits `ask`, `require` and `dismiss`, and draws what is awaited (`asking`). A stage is a pressed button (the one chosen names the bar's pieces): ↑ and ↓ move the focus from stage to stage, over the lines, which Tab reaches with their gestures;
// ← and → move along the tray. Enter, Space or a click on a stage choose it (`stage`), on a line open its piece (`tab`).
import type { CardDetail } from "../../utils/cards";

const props = defineProps<{ detail: Pick<CardDetail, "course" | "outcome" | "groups" | "demands" | "ask_steps" | "type" | "card">; stage?: string; tab?: string; asking?: { type: string; busy: boolean; failure: string } }>();
const emit = defineEmits<{ stage: [stage: string]; tab: [tab: string]; ask: [type: string]; require: [type: string, step: string]; dismiss: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const { lasting } = useFormat();
const root = useTemplateRef<HTMLElement>("root");
const rows = computed(() => cardCourseRail(props.detail));
const pieces = computed(() => new Map(rows.value.flatMap((r) => (r.kind === "stage" ? [[r.stage, cardRailPieces(props.detail, r.pieces)] as const] : []))));
/** What a reader hears of a stage, its row being one button: « Plan, en cours, 7 h 05, implémentation visitée 2 fois ». */
const name = (r: Extract<(typeof rows.value)[number], { kind: "stage" }>) => [r.label, r.ended ? cardOutcomeText(r.ended, tongue.value) : tongue.value.label(STATUS[r.status]), ...(r.seconds > 0 ? [lasting(r.seconds)] : []), ...r.again.map((a) => t("card.course.again", { label: a.label, n: a.visits }))].join(", ");
const STATUS = { current: tk("card.course.current"), visited: tk("card.course.visited"), never: tk("card.course.never") };
const TAG = { expected: tk("card.course.tag.expected"), optional: tk("card.course.tag.optional"), deposited: tk("card.course.tag.deposited"), asked: tk("card.course.tag.asked"), required: tk("card.course.tag.required"), missing: tk("card.course.tag.missing"), answers: tk("card.course.tag.answers"), feedback: tk("card.course.tag.feedback") };
type Line = ReturnType<typeof cardRailPieces>["lines"][number];
/** The tag of a line: what was asked of it, else what the course says of it (a piece that waits, or is decided, is deposited). */
const tag = (l: Line) => tongue.value.label(TAG[l.held ? l.held : l.asked === "required" ? "required" : l.asked ? "asked" : l.state === "expected" || l.state === "optional" ? l.state : "deposited"]);
const busy = (type: string) => !!props.asking?.busy && props.asking.type === type;
const refused = (types: readonly string[]) => (!props.asking?.busy && props.asking?.failure && types.includes(props.asking.type) ? props.asking.failure : "");
/** The stages' arrows: only from a stage (a line's arrows are its own, the tray's are its toolbar's). */
const onKey = (e: KeyboardEvent) => { if ((e.target as HTMLElement).matches?.("[data-stage]")) cardRoveFocus(e, ["ArrowUp", "ArrowDown"], "[data-stage]"); };
/** The name of the icon pointed or focused, said beside the tray. */
const say = ref({ stage: "", label: "" });
const onSay = (stage: string, e: Event) => { say.value = { stage, label: (e.target as HTMLElement).closest?.<HTMLElement>("[data-label]")?.dataset.label ?? "" }; };
/** Once the answer to a gesture is in and nothing is refused, the focus goes to the line asked: the icon it came from is gone (the tray), or has changed (the hand). */
watch(() => props.asking?.busy, (now, was) => {
  const type = props.asking?.type;
  if (was && !now && type && !props.asking?.failure) nextTick(() => root.value?.querySelector<HTMLElement>(`[data-test=card-line-${type}]`)?.focus());
});
</script>

<template>
  <nav ref="root" class="card-course" :aria-label="t('card.course.label')" data-test="card-course">
    <div v-if="$slots.head" class="card-course__head"><slot name="head" /></div>
    <ul @keydown="onKey">
      <template v-for="r in rows" :key="r.key">
        <template v-if="r.kind === 'stage'">
          <li class="card-stage-row" :data-row="r.key">
            <button
              type="button" class="card-stage" :aria-pressed="stage === r.stage" :aria-label="name(r)" data-stage :data-status="r.status" :data-ended="r.ended || undefined" :data-future="r.status === 'never' || undefined" :data-test="`card-stage-${r.stage || 'off'}`"
              @click="emit('stage', r.stage)"
            >
              <i aria-hidden="true" />
              <span class="card-stage__first"><b>{{ r.label }}</b> <span v-if="r.seconds > 0" class="card-stage__time num">{{ lasting(r.seconds) }}</span></span>
              <span class="card-stage__second">
                <span>{{ r.ended ? cardOutcomeText(r.ended, tongue) : tongue.label(STATUS[r.status]) }}</span><span v-if="r.waiting"> · {{ r.waiting }}</span>
                <template v-for="a in r.again" :key="a.label"> · <span class="card-stage__again" aria-hidden="true">{{ a.label }} ×{{ a.visits }}</span><span class="sr-only">{{ t("card.course.again", { label: a.label, n: a.visits }) }}</span></template>
              </span>
            </button>
          </li>
          <template v-for="l in pieces.get(r.stage)!.lines" :key="l.tab">
            <li class="card-piece" :data-row="`line:${l.tab}`" :data-future="r.status === 'never' || undefined" :data-busy="busy(l.tab) || undefined">
              <button type="button" class="card-line" :aria-current="tab === l.tab || undefined" :aria-label="`${l.label}, ${tag(l)}`" :data-test="`card-line-${l.tab}`" @click="emit('tab', l.tab)">
                <i class="card-line__mark" :data-state="l.state" aria-hidden="true" />
                <span class="card-line__name">{{ l.label }}<span v-if="cardDemandMark(detail.demands, l.tab, tongue)" class="card-tab__ask" role="img" :aria-label="cardDemandMark(detail.demands, l.tab, tongue)" :title="cardDemandMark(detail.demands, l.tab, tongue)" :data-missing="detail.demands.some((d) => d.type === l.tab && d.missing) || undefined"><UIcon name="i-lucide-hand-helping" /></span></span>
                <span class="card-line__tag" :data-ask="l.asked || undefined" :data-held="l.held || undefined"><UIcon v-if="l.asked === 'required'" name="i-lucide-lock" aria-hidden="true" />{{ tag(l) }}</span>
              </button>
              <span v-if="l.ask || l.require" class="card-piece__tools">
                <button v-if="l.ask" type="button" class="card-ibtn" :aria-label="t('card.course.ask', { label: l.label })" :data-tip="t('card.course.ask', { label: l.label })" :data-busy="busy(l.tab) || undefined" :aria-disabled="busy(l.tab) || undefined" :data-test="`card-ask-${l.tab}`" @click="!busy(l.tab) && emit('ask', l.tab)"><UIcon name="i-lucide-hand-helping" /></button>
                <button v-else-if="l.require" type="button" class="card-ibtn" :aria-label="t('card.course.require', { label: l.label, step: l.require.label })" :data-tip="t('card.course.require', { label: l.label, step: l.require.label })" :data-busy="busy(l.tab) || undefined" :aria-disabled="busy(l.tab) || undefined" :data-test="`card-require-${l.tab}`" @click="!busy(l.tab) && emit('require', l.tab, l.require.state)"><UIcon name="i-lucide-lock-open" /></button>
              </span>
            </li>
            <li v-if="refused([l.tab])" class="card-refusal" role="alert" :data-row="`refusal:${l.tab}`"><UIcon name="i-lucide-circle-alert" aria-hidden="true" /><span>{{ refused([l.tab]) }}</span><button type="button" class="card-ibtn" :aria-label="t('card.course.dismiss')" @click="emit('dismiss')"><UIcon name="i-lucide-x" /></button></li>
          </template>
          <template v-if="pieces.get(r.stage)!.tray.length">
            <li class="card-tray-row" :data-row="`tray:${r.stage}`">
              <span class="card-tray__lead" aria-hidden="true"><UIcon name="i-lucide-plus" /></span>
              <div class="card-tray" role="toolbar" :aria-label="t('card.course.tray', { stage: r.label })" data-test="card-tray" @keydown="cardRoveFocus($event, ['ArrowLeft', 'ArrowRight'], 'button')" @pointerover="onSay(r.stage, $event)" @focusin="onSay(r.stage, $event)" @pointerleave="say = { stage: '', label: '' }">
                <button v-for="x in pieces.get(r.stage)!.tray" :key="x.tab" type="button" class="card-ibtn" :aria-label="t('card.course.ask', { label: x.label })" :data-type="x.tab" :data-label="x.label" :data-busy="busy(x.tab) || undefined" :aria-disabled="busy(x.tab) || undefined" @click="!busy(x.tab) && emit('ask', x.tab)"><UIcon :name="formIconClass(x.form)" /></button>
                <span class="card-tray__say" data-test="card-tray-say">{{ say.stage === r.stage && say.label ? say.label : t("card.course.trayLead") }}</span>
              </div>
            </li>
            <li v-if="refused(pieces.get(r.stage)!.tray.map((x) => x.tab))" class="card-refusal" role="alert" :data-row="`refusal:${r.stage}`"><UIcon name="i-lucide-circle-alert" aria-hidden="true" /><span>{{ refused(pieces.get(r.stage)!.tray.map((x) => x.tab)) }}</span><button type="button" class="card-ibtn" :aria-label="t('card.course.dismiss')" @click="emit('dismiss')"><UIcon name="i-lucide-x" /></button></li>
          </template>
        </template>
        <li v-else role="presentation" class="card-frieze-decision" :data-row="r.key" :data-status="r.status" :data-future="r.status === 'upcoming' || r.status === 'held' || undefined" :data-test="`card-frieze-${r.decision}`">
          <i aria-hidden="true" />
          <b>{{ r.label }}</b>
          <small v-if="r.status === 'awaited'">{{ t("card.frieze.awaitsDecision") }}</small>
          <small v-else-if="r.status === 'held'" data-test="card-frieze-held">{{ t("card.frieze.held") }}</small>
          <small v-else-if="r.status === 'taken'"><UIcon name="i-lucide-check" data-test="card-frieze-tick" />{{ r.option }}</small>
          <small v-else>{{ t("card.frieze.upcoming") }}</small>
        </li>
      </template>
    </ul>
  </nav>
</template>
