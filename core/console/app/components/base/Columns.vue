<script setup lang="ts">
import type { CardColumn, PlacedCard, TileAgent, TileFaces, TileFolds, TileWatch } from "../../utils/tile";
import type { CardSplit } from "../../utils/split";
import type { AskReply } from "../../utils/receipt";
import type { Lane } from "../../utils/columnOrder";

const props = withDefaults(defineProps<{
  columns: CardColumn[]; strays: PlacedCard[]; busy: boolean; cardTo: (card: { id: number }) => string; sessionTo: (id: string) => string;
  clock?: () => number; folds?: TileFolds; splits?: CardSplit[]; watched?: Record<number, TileWatch>; agents?: Record<string, TileAgent>;
  presence?: { working: string; quiet: string }; owed?: number[]; lanes?: Lane[]; stateTo?: (state: string) => string; depositTo?: (card: { board: string; id: number }, type: string) => string;
}>(), { clock: () => 0, folds: () => ({ dense: false, splits: {}, cards: {} }), splits: () => [], watched: () => ({}), owed: () => [], agents: () => ({}), presence: () => ({ working: "", quiet: "" }), depositTo: undefined, stateTo: undefined, lanes: undefined });
const { t } = useI18n();
/** The rows of cells: one without a lane (the columns), else one per lane, folded or not. */
const rows = computed(() => props.lanes ?? [undefined]);
const bands = computed(() => splitRows(props.splits, props.columns.map((c) => c.id)));
const splitOf = (parent: number) => props.splits.find((x) => x.parent === parent);
const drawing = (col: CardColumn) => columnDrawing({ columns: props.columns, splits: props.splits }, col.id, props.owed);
const groupsOf = (col: CardColumn) => drawing(col).halos;
const owedSet = computed(() => new Set(props.owed));
const isOwed = (p: PlacedCard) => owedSet.value.has(p.card.id);
const pinnedOf = (col: CardColumn) => drawing(col).pinned;
const straysFirst = computed(() => [...props.strays.filter(isOwed), ...props.strays.filter((p) => !isOwed(p))]);
const pinnedIn = (s: { cards: PlacedCard[] }) => s.cards.filter(isOwed).length;
const toneOf = (parent: number) => bands.value.find((b) => b.split.parent === parent)?.tone ?? "family";
const emit = defineEmits<{ relaunch: [card: number]; fold: [card: number, to: boolean]; foldSplit: [parent: number, to: boolean]; keeper: [card: number, by: string]; decide: [card: number]; agent: [id: string]; reply: [card: number, reply: AskReply]; retell: [card: number, line: number] }>();
const isFolded = (p: PlacedCard, byState = false) => tileFolded(props.folds, p.card, byState);
const stateOf = (col: CardColumn, p: PlacedCard) => col.states.find((s) => s.state === p.card.state);
const drawn = computed(() => [...props.columns.flatMap((c) => [...c.states.flatMap((s) => s.cards), ...c.groups.flatMap((g) => g.cards)]), ...props.strays]);
const faces = computed<Record<number, TileFaces>>((before) => keepSame(before, Object.fromEntries(drawn.value.map((p) => [p.card.id, tileFaces(p.activity, props.agents, props.presence, props.sessionTo)]))));
const facesOf = (p: PlacedCard): TileFaces | undefined => faces.value[p.card.id];
const deposits = new WeakMap<object, (type: string) => string>();   // a card's way to its deposits, one function per card as read: the same prop while it is
const depositOf = (p: PlacedCard) => {
  if (!props.depositTo) return undefined;
  const { card } = p;
  let to = deposits.get(card);
  if (!to) { to = (type: string) => props.depositTo!(card, type); deposits.set(card, to); }
  return to;
};
const turns = computed(() => quotaTurns(drawn.value));
const cardHandlerTo = (p: PlacedCard) => (p.activity.handler ? props.sessionTo(p.activity.handler) : "");
</script>

<template>
  <div class="columns" :data-split="splits.length > 0 || undefined" :style="{ '--sk-rows': bands.reduce((n, b) => Math.max(n, b.row + 1), 0) + 1, '--sk-cols': columns.length }" data-test="board-columns">
    <BaseSplitBand v-for="b in bands" :key="b.split.parent" :split="b.split" :to="cardTo({ id: b.split.parent })" :tone="b.tone"
                   :style="{ '--sk-row': b.row + 1, '--sk-from': b.from + 1, '--sk-to': b.to + 1 }"
                   :folded="splitFolded(folds, b.split.parent)" @fold="emit('foldSplit', b.split.parent, !splitFolded(folds, b.split.parent))" />
    <template v-for="lane in rows" :key="lane?.lot ?? ''">
    <section v-for="col in columns" :key="col.id" class="columns__column" :data-test="`board-column-${col.id}`">
      <BaseColumnHead v-if="!lanes" :column="col" :state-to="stateTo">
        <template #drain="{ column }"><slot name="drain" :column="column" /></template>
        <template #limit="{ state }"><slot name="limit" :state="state" /></template>
      </BaseColumnHead>
      <slot v-if="col.states.some((s) => s.start)" name="start" />
      <section v-if="pinnedOf(col).length" class="columns__pinned" data-test="board-pinned">
        <h3 class="columns__pinned-head">{{ t('shell.columns.pinned') }}</h3>
        <BaseCardTile v-for="p in pinnedOf(col)" :key="p.card.id" :placed="p" :state="stateOf(col, p)?.label ?? ''" :labelled="col.states.length > 1" :clock="clock" :busy="busy" :folded="isFolded(p, stateOf(col, p)?.fold)"
                      :to="cardTo(p.card)" :card-handler-to="cardHandlerTo(p)" :watch="watched[p.card.id]" :faces="facesOf(p)" :deposit-to="depositOf(p)" :quota-turn="turns.get(p.card.id)"
                      @relaunch="(card) => emit('relaunch', card)" @decide="(card) => emit('decide', card)" @keeper="(card, by) => emit('keeper', card, by)" @agent="(id) => emit('agent', id)" @reply="(card, r) => emit('reply', card, r)" @retell="(card, line) => emit('retell', card, line)" @fold="(card) => emit('fold', card, !isFolded(p, stateOf(col, p)?.fold))"><template #mark="{ card }"><slot name="mark" :card="card" /></template></BaseCardTile>
      </section>
      <BaseSplitGroup v-for="g in groupsOf(col)" :key="g.parent" :group="g" :split="splitOf(g.parent)" :to="cardTo({ id: g.parent })" :tone="toneOf(g.parent)">
        <template #default="{ placed: p }">
          <p v-if="isOwed(p)" class="columns__state-empty" data-test="board-pinned-trace">{{ t('shell.columns.pinnedHere', { n: 1 }) }}</p>
          <BaseCardTile v-else :placed="p" :state="stateOf(col, p)?.label ?? ''" :labelled="col.states.length > 1" :meta="p.card.id === g.parent ? splitOf(g.parent) : undefined"
                        :clock="clock" :busy="busy" :folded="isFolded(p, stateOf(col, p)?.fold)" :to="cardTo(p.card)" :card-handler-to="cardHandlerTo(p)" :watch="watched[p.card.id]" :faces="facesOf(p)" :deposit-to="depositOf(p)" :quota-turn="turns.get(p.card.id)"
                        @relaunch="(card) => emit('relaunch', card)" @decide="(card) => emit('decide', card)" @keeper="(card, by) => emit('keeper', card, by)" @agent="(id) => emit('agent', id)" @reply="(card, r) => emit('reply', card, r)" @retell="(card, line) => emit('retell', card, line)" @fold="(card) => emit('fold', card, !isFolded(p, stateOf(col, p)?.fold))"><template #mark="{ card }"><slot name="mark" :card="card" /></template></BaseCardTile>
        </template>
      </BaseSplitGroup>
      <div v-for="s in col.states" :key="s.state" class="columns__state" :data-test="`board-state-${s.state}`">
        <div v-if="col.states.length > 1 || s.label !== col.label" class="columns__state-head">
          <span>{{ s.label }}</span><small v-if="s.start">{{ $t('shell.columns.birth') }}</small>
          <NuxtLink v-if="s.end && s.total > 0 && stateTo" :to="stateTo(s.state)" class="columns__state-total columns__see-all" :data-test="`board-state-all-${s.state}`">{{ $t('shell.columns.seeAll', { n: s.total }) }}</NuxtLink>
          <span v-else-if="s.end && s.total > 0" class="num columns__state-total" :data-test="`board-state-total-${s.state}`">{{ s.total }}</span>
          <slot v-if="col.states.length > 1" name="limit" :state="s.state" />
        </div>
        <BaseCardTile v-for="p in s.cards.filter((c) => !isOwed(c))" :key="p.card.id" :placed="p" :state="s.label" :clock="clock" :busy="busy" :folded="isFolded(p, s.fold)"
                      :to="cardTo(p.card)" :card-handler-to="cardHandlerTo(p)" :watch="watched[p.card.id]" :faces="facesOf(p)" :deposit-to="depositOf(p)" :quota-turn="turns.get(p.card.id)"
                      @relaunch="(card) => emit('relaunch', card)" @decide="(card) => emit('decide', card)" @keeper="(card, by) => emit('keeper', card, by)" @agent="(id) => emit('agent', id)" @reply="(card, r) => emit('reply', card, r)" @retell="(card, line) => emit('retell', card, line)" @fold="(card) => emit('fold', card, !isFolded(p, s.fold))"><template #mark="{ card }"><slot name="mark" :card="card" /></template></BaseCardTile>
        <p v-if="pinnedIn(s) > 0" class="columns__state-empty" data-test="board-pinned-trace">{{ t('shell.columns.pinnedHere', { n: pinnedIn(s) }) }}</p>
        <p v-if="col.states.length > 1 && s.grouped > 0" class="columns__state-empty" data-kind="above" data-test="split-above">{{ t('shell.split.above', { n: s.grouped }) }}</p>
        <p v-else-if="!s.cards.length && !s.grouped" class="columns__state-empty">—</p>
      </div>
    </section>
    </template>
  </div>
  <section v-if="strays.length" class="columns__strays" data-test="board-strays">
    <h2>{{ $t('shell.columns.strays') }}</h2>
    <p>{{ $t('shell.columns.straysText') }}</p>
    <BaseCardTile v-for="p in straysFirst" :key="p.card.id" :placed="p" :state="p.card.state || $t('shell.columns.noState')" stray :clock="clock" :busy="busy" :folded="isFolded(p)"
                  :to="cardTo(p.card)" :card-handler-to="cardHandlerTo(p)" :watch="watched[p.card.id]" :faces="facesOf(p)" :deposit-to="depositOf(p)" :quota-turn="turns.get(p.card.id)"
                  @relaunch="(card) => emit('relaunch', card)" @decide="(card) => emit('decide', card)" @keeper="(card, by) => emit('keeper', card, by)" @agent="(id) => emit('agent', id)" @reply="(card, r) => emit('reply', card, r)" @retell="(card, line) => emit('retell', card, line)" @fold="(card) => emit('fold', card, !isFolded(p))"><template #mark="{ card }"><slot name="mark" :card="card" /></template></BaseCardTile>
  </section>
</template>
