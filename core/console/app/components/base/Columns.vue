<script setup lang="ts">
import type { CardColumn, PlacedCard, TileAgent, TileFaces, TileFolds, TileWatch } from "../../utils/tile";
import type { CardSplit } from "../../utils/split";
import type { AskReply } from "../../utils/receipt";
import type { Lane } from "../../utils/columnOrder";
import BaseLaterTile from "./LaterTile.ts";

const props = withDefaults(defineProps<{
  columns: CardColumn[]; strays: PlacedCard[]; busy: boolean; cardTo: (card: { id: number }) => string; sessionTo: (id: string) => string;
  clock?: () => number; folds?: TileFolds; splits?: CardSplit[]; watched?: Record<number, TileWatch>; agents?: Record<string, TileAgent>;
  presence?: { working: string; quiet: string }; owed?: number[]; lanes?: Lane[]; stateTo?: (state: string, lot?: string) => string; depositTo?: (card: { board: string; id: number }, type: string) => string;
}>(), { clock: () => 0, folds: () => ({ dense: false, splits: {}, cards: {} }), splits: () => [], watched: () => ({}), owed: () => [], agents: () => ({}), presence: () => ({ working: "", quiet: "" }), depositTo: undefined, stateTo: undefined, lanes: undefined });
const { t } = useI18n();
provide(TILE_DRAWN_AT, props.clock());
const docked = underHead();
/** The rows of cells: one without a lane (the columns), else one per lane, folded or not. */
const rows = computed(() => props.lanes ?? [undefined]);
const bands = computed(() => splitRows(props.splits, props.columns.map((c) => c.id)));
const splitOf = (parent: number) => props.splits.find((x) => x.parent === parent);
/** What each cell draws, one a lane and a column, made once a read. */
const cells = computed(() => new Map(rows.value.map((lane) => [lane?.lot, new Map(props.columns.map((col) => [col.id, columnDrawing({ columns: props.columns, splits: props.splits }, col.id, props.owed, lane?.lot)]))])));
const drawing = (col: CardColumn, lot?: string) => cells.value.get(lot)!.get(col.id)!;
const groupsOf = (col: CardColumn, lot?: string) => drawing(col, lot).halos;
const owedSet = computed(() => new Set(props.owed));
const isOwed = (p: PlacedCard) => owedSet.value.has(p.card.id);
const pinnedOf = (col: CardColumn, lot?: string) => drawing(col, lot).pinned;
/** Where a state's « voir les N » leads, by lane: empty when the page has no word for it (the lane of no lot). */
const seeAllTo = (s: { state: string }, lane?: Lane) => props.stateTo?.(s.state, lane?.lot) ?? "";
/** The grid by lanes, in rows: the bands, the start slot's row, then for each lane its head and its cells. */
const bandRows = computed(() => bands.value.reduce((n, b) => Math.max(n, b.row + 1), 0));
const headRow = (i: number) => bandRows.value + 2 + 2 * i;
const birth = computed(() => props.columns.findIndex((c) => c.states.some((s) => s.start)));
/** The heads' track follows the cells' scroll, written straight to the style: a reactive offset would draw every cell at each scroll event. */
const track = ref<HTMLElement>();
const grid = ref<HTMLElement>();
const follow = () => { if (track.value && grid.value) track.value.style.transform = `translateX(${-grid.value.scrollLeft}px)`; };
/** The column a phone shows (one a screen): it changes when the scroll reaches another, never at each scroll event. */
const at = ref(0);
const screen = () => { const g = grid.value; return g ? (g.scrollWidth + (parseFloat(getComputedStyle(g).columnGap) || 0)) / props.columns.length : 0; };
const scrolled = () => { if (props.lanes) follow(); const w = screen(); if (w) at.value = Math.round(grid.value!.scrollLeft / w); };
const go = (column: number) => { grid.value?.scrollTo({ left: column * screen(), behavior: "smooth" }); };
watch(track, follow, { flush: "post" });   // a track born while the cells are already scrolled (the switch to lanes) starts at their offset
/** The strays, those owed to the Director first (card 475). */
const straysFirst = computed(() => [...props.strays.filter(isOwed), ...props.strays.filter((p) => !isOwed(p))]);
const pinnedIn = (s: { cards: PlacedCard[] }) => s.cards.filter(isOwed).length;
const toneOf = (parent: number) => bands.value.find((b) => b.split.parent === parent)?.tone ?? "family";
const emit = defineEmits<{ relaunch: [card: number]; fold: [card: number, to: boolean]; foldSplit: [parent: number, to: boolean]; keeper: [card: number, by: string]; decide: [card: number]; agent: [id: string]; reply: [card: number, reply: AskReply]; retell: [card: number, line: number] }>();
const isFolded = (p: PlacedCard, byState = false) => tileFolded(props.folds, p.card, byState || tileFar(p));
const stateOf = (col: CardColumn, p: PlacedCard) => col.states.find((s) => s.state === p.card.state);
/** The cards whose tiles are drawn whole at once (NearTile.vue): the first of each cell, from its head down, and of the strays. */
const atOnce = computed(() => new Set([
  ...rows.value.flatMap((lane) => props.columns.map((col) => wholeAtOnce(cellOrder(drawing(col, lane?.lot), props.owed), (p) => isFolded(p, stateOf(col, p)?.fold)))),
  wholeAtOnce(straysFirst.value, (p) => isFolded(p)),
].flatMap((first) => first.map((p) => p.card.id))));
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
</script>

<template>
  <BaseColumnTabs v-if="columns.length > 1" :columns="columns" :at="at" @go="go" />
  <div v-if="lanes" ref="docked" class="columns__heads" data-test="board-heads">
    <div ref="track" class="columns__track" :style="{ '--sk-cols': columns.length }">
      <div v-for="col in columns" :key="col.id" class="columns__headcell" :data-test="`board-head-${col.id}`">
        <BaseColumnHead :column="col" :state-to="stateTo" lanes>
          <template #drain="{ column }"><slot name="drain" :column="column" /></template>
          <template #limit="{ state }"><slot name="limit" :state="state" /></template>
        </BaseColumnHead>
      </div>
    </div>
  </div>
  <div ref="grid" class="columns" :data-split="splits.length > 0 || undefined" :data-lanes="lanes ? '' : undefined" :style="{ '--sk-rows': bandRows + 1, '--sk-cols': columns.length }" data-test="board-columns" @scroll.passive="scrolled">
    <BaseSplitBand v-for="b in bands" :key="b.split.parent" :split="b.split" :to="cardTo({ id: b.split.parent })" :tone="b.tone"
                   :style="{ '--sk-row': b.row + 1, '--sk-from': b.from + 1, '--sk-to': b.to + 1 }"
                   :folded="splitFolded(folds, b.split.parent)" @fold="emit('foldSplit', b.split.parent, !splitFolded(folds, b.split.parent))" />
    <div v-if="lanes && birth >= 0" class="columns__start" :style="{ '--sk-row': bandRows + 1, '--sk-col': birth + 1 }"><slot name="start" /></div>
    <template v-for="(lane, i) in rows" :key="lane?.lot ?? ''">
    <div v-if="lane" class="columns__lane" :style="{ '--sk-row': headRow(i) }" :data-lane-head="lane.lot"><slot name="lane" :lane="lane" /></div>
    <template v-if="!lane?.folded">
    <section v-for="(col, c) in columns" :key="col.id" class="columns__column" :data-lane="lane?.lot" :style="lane ? { '--sk-row': headRow(i) + 1, '--sk-col': c + 1 } : undefined" :data-test="`board-column-${col.id}`">
      <BaseColumnHead v-if="!lanes" :column="col" :state-to="stateTo">
        <template #drain="{ column }"><slot name="drain" :column="column" /></template>
        <template #limit="{ state }"><slot name="limit" :state="state" /></template>
      </BaseColumnHead>
      <slot v-if="!lane && col.states.some((s) => s.start)" name="start" />
      <section v-if="pinnedOf(col, lane?.lot).length" class="columns__pinned" data-test="board-pinned">
        <h3 class="columns__pinned-head">{{ t('shell.columns.pinned') }}</h3>
        <BaseLaterTile v-for="p in pinnedOf(col, lane?.lot)" :key="p.card.id" :whole="atOnce.has(p.card.id)" :placed="p" :state="stateOf(col, p)?.label ?? ''" :labelled="col.states.length > 1" :clock="clock" :busy="busy" :folded="isFolded(p, stateOf(col, p)?.fold)"
                      :to="cardTo(p.card)" :session-to="sessionTo" :watch="watched[p.card.id]" :faces="facesOf(p)" :deposit-to="depositOf(p)" :quota-turn="turns.get(p.card.id)"
                      @relaunch="(card) => emit('relaunch', card)" @decide="(card) => emit('decide', card)" @keeper="(card, by) => emit('keeper', card, by)" @agent="(id) => emit('agent', id)" @reply="(card, r) => emit('reply', card, r)" @retell="(card, line) => emit('retell', card, line)" @fold="(card) => emit('fold', card, !isFolded(p, stateOf(col, p)?.fold))"><template #mark="{ card }"><slot name="mark" :card="card" /></template></BaseLaterTile>
      </section>
      <BaseSplitGroup v-for="g in groupsOf(col, lane?.lot)" :key="g.parent" :group="g" :total="splitOf(g.parent)?.total" :tone="toneOf(g.parent)">
        <template #default="{ placed: p }">
          <p v-if="isOwed(p)" class="columns__state-empty" data-test="board-pinned-trace">{{ t('shell.columns.pinnedHere', { n: 1 }) }}</p>
          <BaseLaterTile v-else :placed="p" :state="stateOf(col, p)?.label ?? ''" :labelled="col.states.length > 1" :meta="p.card.id === g.parent ? splitOf(g.parent) : undefined"
                        :clock="clock" :busy="busy" :folded="isFolded(p, stateOf(col, p)?.fold)" :to="cardTo(p.card)" :session-to="sessionTo" :watch="watched[p.card.id]" :faces="facesOf(p)" :deposit-to="depositOf(p)" :quota-turn="turns.get(p.card.id)"
                        @relaunch="(card) => emit('relaunch', card)" @decide="(card) => emit('decide', card)" @keeper="(card, by) => emit('keeper', card, by)" @agent="(id) => emit('agent', id)" @reply="(card, r) => emit('reply', card, r)" @retell="(card, line) => emit('retell', card, line)" @fold="(card) => emit('fold', card, !isFolded(p, stateOf(col, p)?.fold))"><template #mark="{ card }"><slot name="mark" :card="card" /></template></BaseLaterTile>
        </template>
      </BaseSplitGroup>
      <div v-for="s in drawing(col, lane?.lot).states" :key="s.state" class="columns__state" :data-test="`board-state-${s.state}`">
        <div v-if="col.states.length > 1 || s.label !== col.label || (lane && s.end && s.total > 0)" class="columns__state-head">
          <span>{{ s.label }}</span><small v-if="s.start">{{ $t('shell.columns.birth') }}</small>
          <NuxtLink v-if="s.end && s.total > 0 && seeAllTo(s, lane)" :to="seeAllTo(s, lane)" class="columns__state-total columns__see-all" :data-test="`board-state-all-${s.state}`">{{ $t('shell.columns.seeAll', { n: s.total }) }}</NuxtLink>
          <span v-else-if="s.end && s.total > 0" class="num columns__state-total" :data-test="`board-state-total-${s.state}`">{{ s.total }}</span>
          <slot v-if="!lane && col.states.length > 1" name="limit" :state="s.state" />
        </div>
        <BaseLaterTile v-for="p in s.cards.filter((c) => !isOwed(c))" :key="p.card.id" :whole="atOnce.has(p.card.id)" :placed="p" :state="s.label" :clock="clock" :busy="busy" :folded="isFolded(p, s.fold)"
                      :to="cardTo(p.card)" :session-to="sessionTo" :watch="watched[p.card.id]" :faces="facesOf(p)" :deposit-to="depositOf(p)" :quota-turn="turns.get(p.card.id)"
                      @relaunch="(card) => emit('relaunch', card)" @decide="(card) => emit('decide', card)" @keeper="(card, by) => emit('keeper', card, by)" @agent="(id) => emit('agent', id)" @reply="(card, r) => emit('reply', card, r)" @retell="(card, line) => emit('retell', card, line)" @fold="(card) => emit('fold', card, !isFolded(p, s.fold))"><template #mark="{ card }"><slot name="mark" :card="card" /></template></BaseLaterTile>
        <p v-if="pinnedIn(s) > 0" class="columns__state-empty" data-test="board-pinned-trace">{{ t('shell.columns.pinnedHere', { n: pinnedIn(s) }) }}</p>
        <p v-if="!s.cards.length && !s.grouped && !(lane && s.total > 0)" class="columns__state-empty">—</p>
      </div>
    </section>
    </template>
    </template>
  </div>
  <section v-if="strays.length" class="columns__strays" data-test="board-strays">
    <h2>{{ $t('shell.columns.strays') }}</h2>
    <p>{{ $t('shell.columns.straysText') }}</p>
    <BaseLaterTile v-for="p in straysFirst" :key="p.card.id" :whole="atOnce.has(p.card.id)" :placed="p" :state="p.card.state || $t('shell.columns.noState')" stray :clock="clock" :busy="busy" :folded="isFolded(p)"
                  :to="cardTo(p.card)" :session-to="sessionTo" :watch="watched[p.card.id]" :faces="facesOf(p)" :deposit-to="depositOf(p)" :quota-turn="turns.get(p.card.id)"
                  @relaunch="(card) => emit('relaunch', card)" @decide="(card) => emit('decide', card)" @keeper="(card, by) => emit('keeper', card, by)" @agent="(id) => emit('agent', id)" @reply="(card, r) => emit('reply', card, r)" @retell="(card, line) => emit('retell', card, line)" @fold="(card) => emit('fold', card, !isFolded(p))"><template #mark="{ card }"><slot name="mark" :card="card" /></template></BaseLaterTile>
  </section>
</template>
