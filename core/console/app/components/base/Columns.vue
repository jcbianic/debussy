<script setup lang="ts">
// The board in columns, as the brick gives them, for every page that draws a board's cards: each column carries its states, each state
// its cards, each card what it is doing (its activity, ADR 0023), drawn by BaseCardTile. The Director moves no card: its handler
// does (ADR 0065). The state a card is born in
// offers the `start` slot, and every tile the `mark` slot (given its `card`: where the page says what the card comes from), where the page puts its way to create one. The `drain` slot, only for a column whose board asks for its drain (`CardColumn.drain`, card 175), is where a page draws the time the column takes to empty, in its head before the limit; it is given the `column`. The `limit` slot is where a page draws what holds a state's cards back: in the head of a column that has one state, in the head of each state of one that has several. The cards whose state is not the board's are apart. An end state's head carries its `total`, its cards being only the first of its order: with `stateTo`, the page of the state's cards, it is the link « voir les N » (in the head of a column of one state, else of the state). A card is
// folded to a line when the page says so (`folds`: all at once, a mother's sub-cards at once, or one by one; the order of precedence is `tileFolded`'s), or by default when its state says so (`fold`, the board's). The routes are the page's: `cardTo` names a card's page,
// `sessionTo` a session's, by its id. The splits of the board (ADR 0069) are bands above the columns (BaseSplitBand), each from its first
// to its last column, on the rows `splitRows` gives them; a band links her parent card's page, on the board named by `board`. In a column,
// the sub-cards of a split stand together in a halo above the column's own cards (`CardColumn.groups`, BaseSplitGroup), the parent card
// first in a meta tile when she is there, else her ghost; a state whose sub-cards are in a halo (`grouped`) points up to it. The halo never folds: its sub-cards follow their mother's order, which her band's button flips (`foldSplit`).
// A card owed to the Director (`owed`, the numbers the page reads from the brick: the pill's own list) is pinned: drawn once, in the block « À vous · épinglées » at the head of its column, after the start slot, its place keeping a trace. Only its number is read, never its word.
// A card's tile draws its faces with `tileFaces`: its handler as the agent `agents` gives for it (by the id its activity names), then every other participant (at work or at rest),
// with the page's words of presence (`presence`); an agent off the team is linked to its session. A click on a face emits `agent`. A deposit's pill leads where `depositTo` says.
// The tiles read their times from the page's clock (`clock`, a getter that never changes): a tick redraws only a tile whose words it changed.
// A card's faces and its deposit's link stay the same while it reads the same: a read that changed one card (`keepSame` keeps the others) redraws its tile alone.
import type { CardColumn, PlacedCard, TileAgent, TileFaces, TileFolds, TileWatch } from "../../utils/tile";
import type { CardSplit } from "../../utils/split";
import type { AskReply } from "../../utils/receipt";

const props = withDefaults(defineProps<{
  columns: CardColumn[]; strays: PlacedCard[]; busy: boolean; cardTo: (card: { board: string; id: number }) => string; sessionTo: (id: string) => string;
  clock?: () => number; folds?: TileFolds; splits?: CardSplit[]; board?: string; watched?: Record<number, TileWatch>; agents?: Record<string, TileAgent>;
  presence?: { working: string; quiet: string }; owed?: number[]; stateTo?: (state: string) => string; depositTo?: (card: { board: string; id: number }, type: string) => string;
}>(), { clock: () => 0, folds: () => ({ dense: false, splits: {}, cards: {} }), splits: () => [], board: "", watched: () => ({}), owed: () => [], agents: () => ({}), presence: () => ({ working: "", quiet: "" }), depositTo: undefined, stateTo: undefined });
const { t } = useI18n();
const bands = computed(() => splitRows(props.splits, props.columns.map((c) => c.id)));
const splitOf = (parent: number) => props.splits.find((x) => x.parent === parent);
/** What a column draws at its head, from the one model the card page walks too (`columnDrawing`, card 497). */
const drawing = (col: CardColumn) => columnDrawing({ columns: props.columns, splits: props.splits }, col.id, props.owed);
const groupsOf = (col: CardColumn) => drawing(col).halos;
const owedSet = computed(() => new Set(props.owed));
const isOwed = (p: PlacedCard) => owedSet.value.has(p.card.id);
const pinnedOf = (col: CardColumn) => drawing(col).pinned;
/** The strays, those owed to the Director first (card 475). */
const straysFirst = computed(() => [...props.strays.filter(isOwed), ...props.strays.filter((p) => !isOwed(p))]);
const pinnedIn = (s: { cards: PlacedCard[] }) => s.cards.filter(isOwed).length;
const toneOf = (parent: number) => bands.value.find((b) => b.split.parent === parent)?.tone ?? "family";
const emit = defineEmits<{ relaunch: [card: number]; fold: [card: number, to: boolean]; foldSplit: [parent: number, to: boolean]; keeper: [card: number, by: string]; decide: [card: number]; agent: [id: string]; reply: [card: number, reply: AskReply]; retell: [card: number, line: number] }>();
const isFolded = (p: PlacedCard, byState = false) => tileFolded(props.folds, p.card, byState);
/** Whether the state of a halo's card is folded by its board by default, and the state's name when the column has several. */
const stateOf = (col: CardColumn, p: PlacedCard) => col.states.find((s) => s.state === p.card.state);
/** Every card drawn on the page, its columns' then the strays. */
const drawn = computed(() => [...props.columns.flatMap((c) => [...c.states.flatMap((s) => s.cards), ...c.groups.flatMap((g) => g.cards)]), ...props.strays]);
/** Every tile's faces, by its card (its handler, quiet where no session of the card runs, then the agents at work on it), kept as they were
 *  where they say the same: a read that changed one card gives the others the same faces. */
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
/** The order the quota cut the cards on the page in (a card's place in line for it), counted over every card drawn. */
const turns = computed(() => quotaTurns(drawn.value));
const cardHandlerTo = (p: PlacedCard) => (p.activity.handler ? props.sessionTo(p.activity.handler) : "");
</script>

<template>
  <div class="columns" :data-split="splits.length > 0 || undefined" :style="{ '--sk-rows': bands.reduce((n, b) => Math.max(n, b.row + 1), 0) + 1, '--sk-cols': columns.length }" data-test="board-columns">
    <BaseSplitBand v-for="b in bands" :key="b.split.parent" :split="b.split" :to="cardTo({ board, id: b.split.parent })" :tone="b.tone"
                   :style="{ '--sk-row': b.row + 1, '--sk-from': b.from + 1, '--sk-to': b.to + 1 }"
                   :folded="splitFolded(folds, b.split.parent)" @fold="emit('foldSplit', b.split.parent, !splitFolded(folds, b.split.parent))" />
    <section v-for="col in columns" :key="col.id" class="columns__column" :data-test="`board-column-${col.id}`">
      <header class="columns__head">
        <b :title="col.label">{{ col.label }}</b>
        <span class="columns__head-end"><slot v-if="col.drain" name="drain" :column="col" /><slot v-if="col.states.length === 1" name="limit" :state="col.states[0]!.state" /><NuxtLink v-if="stateTo && col.states.length === 1 && col.states[0]!.end && col.states[0]!.total > 0" :to="stateTo(col.states[0]!.state)" class="columns__see-all" :data-test="`board-state-all-${col.states[0]!.state}`">{{ $t('shell.columns.seeAll', { n: col.states[0]!.total }) }}</NuxtLink><span v-else class="num">{{ col.count }}</span></span>
      </header>
      <slot v-if="col.states.some((s) => s.start)" name="start" />
      <section v-if="pinnedOf(col).length" class="columns__pinned" data-test="board-pinned">
        <h3 class="columns__pinned-head">{{ t('shell.columns.pinned') }}</h3>
        <BaseCardTile v-for="p in pinnedOf(col)" :key="p.card.id" :placed="p" :state="stateOf(col, p)?.label ?? ''" :labelled="col.states.length > 1" :clock="clock" :busy="busy" :folded="isFolded(p, stateOf(col, p)?.fold)"
                      :to="cardTo(p.card)" :card-handler-to="cardHandlerTo(p)" :watch="watched[p.card.id]" :faces="facesOf(p)" :deposit-to="depositOf(p)" :quota-turn="turns.get(p.card.id)"
                      @relaunch="(card) => emit('relaunch', card)" @decide="(card) => emit('decide', card)" @keeper="(card, by) => emit('keeper', card, by)" @agent="(id) => emit('agent', id)" @reply="(card, r) => emit('reply', card, r)" @retell="(card, line) => emit('retell', card, line)" @fold="(card) => emit('fold', card, !isFolded(p, stateOf(col, p)?.fold))"><template #mark="{ card }"><slot name="mark" :card="card" /></template></BaseCardTile>
      </section>
      <BaseSplitGroup v-for="g in groupsOf(col)" :key="g.parent" :group="g" :split="splitOf(g.parent)" :to="cardTo({ board, id: g.parent })" :tone="toneOf(g.parent)">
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
  </div>
  <section v-if="strays.length" class="columns__strays" data-test="board-strays">
    <h2>{{ $t('shell.columns.strays') }}</h2>
    <p>{{ $t('shell.columns.straysText') }}</p>
    <BaseCardTile v-for="p in straysFirst" :key="p.card.id" :placed="p" :state="p.card.state || $t('shell.columns.noState')" stray :clock="clock" :busy="busy" :folded="isFolded(p)"
                  :to="cardTo(p.card)" :card-handler-to="cardHandlerTo(p)" :watch="watched[p.card.id]" :faces="facesOf(p)" :deposit-to="depositOf(p)" :quota-turn="turns.get(p.card.id)"
                  @relaunch="(card) => emit('relaunch', card)" @decide="(card) => emit('decide', card)" @keeper="(card, by) => emit('keeper', card, by)" @agent="(id) => emit('agent', id)" @reply="(card, r) => emit('reply', card, r)" @retell="(card, line) => emit('retell', card, line)" @fold="(card) => emit('fold', card, !isFolded(p))"><template #mark="{ card }"><slot name="mark" :card="card" /></template></BaseCardTile>
  </section>
</template>
