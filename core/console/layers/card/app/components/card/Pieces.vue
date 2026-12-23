<script setup lang="ts">
// The index of the card's pieces, by the groups of its type (cardPieces): a line per piece, and at the foot of each group the little line that asks an optional one.
// Under 900 px it folds under « Pièces N » (the fold is drawn everywhere and hidden by the stylesheet above).
import { cardRoveFocus } from "../../utils/cardFocus.ts";
import type { CardPieceGroup, CardPieceLine } from "../../utils/cardPieces.ts";

const props = withDefaults(defineProps<{ groups: readonly CardPieceGroup[]; tab: string; count: number; fresh?: readonly string[]; asking?: { type: string; busy: boolean; failure: string } }>(), { fresh: () => [], asking: undefined });
const emit = defineEmits<{ tab: [tab: string]; ask: [type: string]; require: [type: string, step: string]; dismiss: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const root = useTemplateRef<HTMLElement>("root");
const open = ref(false);
watch(() => props.tab, () => { open.value = false; });
const named = computed(() => props.groups.some((g) => g.label));
const TAG = { expected: tk("card.course.tag.expected"), optional: tk("card.course.tag.optional"), deposited: tk("card.course.tag.deposited") };
const ASKED = { optional: tk("card.course.tag.asked"), required: tk("card.course.tag.required") };
const HELD = { missing: tk("card.pieces.missing"), answers: tk("card.course.tag.answers"), feedback: tk("card.course.tag.feedback") };
type Chip = { kind: "you" | "bad" | "warn" | "ask" | "ok" | "no" | "new"; icon: string; said: string; text?: string };
/** One mark per line, the most pressing first. */
function chip(l: CardPieceLine): Chip | null {
  if (l.awaits === "decision") return { kind: "you", icon: "i-lucide-gavel", said: t("card.pieces.decide") };
  if (l.awaits) return { kind: "you", icon: "i-lucide-message-circle-question", said: l.open ? t("card.questions.open", { n: l.open }) : t("card.pieces.answer") };
  if (l.held) return { kind: l.held === "missing" ? "bad" : "warn", icon: "i-lucide-circle-alert", said: tongue.value.label(HELD[l.held]) };
  if (l.asked) return { kind: "ask", icon: l.asked === "required" ? "i-lucide-lock" : "i-lucide-hand-helping", said: tongue.value.label(ASKED[l.asked]) };
  if (props.fresh.includes(l.type)) return { kind: "new", icon: "", said: t("card.pieces.fresh") };
  if (l.verdict) return { kind: l.verdict.green ? "ok" : "no", icon: l.verdict.green ? "i-lucide-check" : "", said: t("card.pieces.verdict", { label: l.verdict.label, option: l.verdict.option }), text: l.verdict.option };
  return null;
}
const rows = computed(() => props.groups.map((g) => ({
  ...g,
  name: g.label || (named.value ? t("card.pieces.others") : ""),
  deposited: g.lines.filter((l) => l.version > 0).length,
  lines: g.lines.map((l) => {
    const mark = chip(l);
    return { ...l, mark, said: [l.label, mark?.said ?? tongue.value.label(TAG[l.version ? "deposited" : l.state === "optional" ? "optional" : "expected"]), ...(l.version > 1 ? [t("card.pieces.version", { n: l.version })] : [])].join(", ") };
  }),
})));
const busy = (type: string) => !!props.asking?.busy && props.asking.type === type;
const refused = (types: readonly { type: string }[]) => (!props.asking?.busy && props.asking?.failure && types.some((x) => x.type === props.asking!.type) ? props.asking.failure : "");
const say = ref({ group: "", label: "" });
const onSay = (group: string, e: Event) => { say.value = { group, label: (e.target as HTMLElement).closest?.<HTMLElement>("[data-label]")?.dataset.label ?? "" }; };
/** Once the answer is in and nothing is refused, the focus goes to the line asked: the icon it came from is gone (the little line) or has changed (the hand). */
watch(() => props.asking?.busy, (now, was) => {
  const type = props.asking?.type;
  if (was && !now && type && !props.asking?.failure) nextTick(() => root.value?.querySelector<HTMLElement>(`[data-test=card-line-${type}]`)?.focus());
});
</script>

<template>
  <div ref="root" class="card-pieces">
    <button type="button" class="card-fold" :aria-expanded="open" data-test="card-fold" @click="open = !open">
      {{ t("card.pieces.fold") }} <span class="num">{{ count }}</span><UIcon name="i-lucide-chevron-down" aria-hidden="true" />
    </button>
    <div class="card-index">
      <section v-for="g in rows" :key="g.label" class="card-grp" :data-group="g.label" data-test="card-group">
        <h2 v-if="g.name">{{ g.name }}<span class="num">{{ g.deposited }}</span></h2>
        <ul>
          <template v-for="l in g.lines" :key="l.type">
            <li class="card-piece" :data-busy="busy(l.type) || undefined">
              <button type="button" class="card-it" :aria-current="tab === l.type || undefined" :aria-label="l.said" :title="l.said" :data-tab="l.type" :data-ghost="l.version ? undefined : ''" :data-state="l.state" :data-test="`card-line-${l.type}`" @click="open = false; emit('tab', l.type)">
                <UIcon v-if="l.version" :name="formIconClass(l.form)" class="card-it__form" aria-hidden="true" />
                <i v-else class="card-it__ring" aria-hidden="true" />
                <span class="card-it__name">{{ l.label }}</span>
                <span v-if="l.version > 1" class="card-it__v num">{{ t("card.pieces.version", { n: l.version }) }}</span>
                <span v-if="l.mark" class="card-chip" :data-k="l.mark.kind" aria-hidden="true"><UIcon v-if="l.mark.icon" :name="l.mark.icon" />{{ l.mark.text }}<i v-if="l.mark.kind === 'new'" /></span>
              </button>
              <span v-if="l.ask || l.require" class="card-piece__tools">
                <button v-if="l.ask" type="button" class="card-ibtn" :aria-label="t('card.course.ask', { label: l.label })" :data-tip="t('card.course.ask', { label: l.label })" :data-busy="busy(l.type) || undefined" :aria-disabled="busy(l.type) || undefined" :data-test="`card-ask-${l.type}`" @click="!busy(l.type) && emit('ask', l.type)"><UIcon name="i-lucide-hand-helping" /></button>
                <button v-else-if="l.require" type="button" class="card-ibtn" :aria-label="t('card.course.require', { label: l.label, step: l.require.label })" :data-tip="t('card.course.require', { label: l.label, step: l.require.label })" :data-busy="busy(l.type) || undefined" :aria-disabled="busy(l.type) || undefined" :data-test="`card-require-${l.type}`" @click="!busy(l.type) && emit('require', l.type, l.require.state)"><UIcon name="i-lucide-lock-open" /></button>
              </span>
            </li>
            <li v-if="refused([l])" class="card-refusal" role="alert"><UIcon name="i-lucide-circle-alert" aria-hidden="true" /><span>{{ refused([l]) }}</span><button type="button" class="card-ibtn" :aria-label="t('card.course.dismiss')" @click="emit('dismiss')"><UIcon name="i-lucide-x" /></button></li>
          </template>
          <template v-if="g.offers.length">
            <li class="card-tray-row">
              <span class="card-tray__lead" aria-hidden="true"><UIcon name="i-lucide-plus" /></span>
              <div class="card-tray" role="toolbar" :aria-label="t('card.course.tray', { stage: g.name })" data-test="card-tray" @keydown="cardRoveFocus($event, ['ArrowLeft', 'ArrowRight'], 'button')" @pointerover="onSay(g.label, $event)" @focusin="onSay(g.label, $event)" @pointerleave="say = { group: '', label: '' }">
                <button v-for="x in g.offers" :key="x.type" type="button" class="card-ibtn" :aria-label="t('card.course.ask', { label: x.label })" :data-type="x.type" :data-label="x.label" :data-busy="busy(x.type) || undefined" :aria-disabled="busy(x.type) || undefined" :data-test="`card-ask-${x.type}`" @click="!busy(x.type) && emit('ask', x.type)"><UIcon :name="formIconClass(x.form)" /></button>
                <span class="card-tray__say" data-test="card-tray-say">{{ say.group === g.label && say.label ? say.label : t("card.course.trayLead") }}</span>
              </div>
            </li>
            <li v-if="refused(g.offers)" class="card-refusal" role="alert"><UIcon name="i-lucide-circle-alert" aria-hidden="true" /><span>{{ refused(g.offers) }}</span><button type="button" class="card-ibtn" :aria-label="t('card.course.dismiss')" @click="emit('dismiss')"><UIcon name="i-lucide-x" /></button></li>
          </template>
        </ul>
      </section>
    </div>
  </div>
</template>
