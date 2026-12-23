<script setup lang="ts">
// What waits on a board, in the order the Director reads it: first what waits for him (the cards that ask him an answer, then those that await his verdict,
// each a whole link to its card with how long it has waited), then what waits for each other Director, neutral, then, below a rule, what the machine holds, by reason (its board is full, its start is to come,
// its state is full or paused, a barrier holds it), each card a link with its place in line and since when. The brick listed and ordered them (`fold`); this draws them.
// A long group shows its first `FIRST`, those that waited longest, and the rest on demand: a board that has a hundred cards in line draws ten, not a hundred.
// A read that failed is said, never turned into « Rien ne vous attend. ». Presenter: it takes the fold, it draws it; how long each card has waited
// is worded from the page's clock (`clock`) in a computed, so a tick redraws only a wait whose words it changed.
import type { BoardWaiting, BoardWaitingFold, BoardWaitingGroup } from "../../utils/boardWaiting";

const props = defineProps<{ board: string; fold: BoardWaitingFold; clock: () => number }>();
const { t } = useI18n();
const tongue = useTongue();
const FIRST = 8;
const whole = ref<string[]>([]);   // the groups shown whole, by reason
const shownOf = (g: BoardWaitingGroup) => (whole.value.includes(g.reason) || g.cards.length <= FIRST + 1 ? g.cards : g.cards.slice(0, FIRST));
const restOf = (g: BoardWaitingGroup) => g.cards.length - shownOf(g).length;
/** How long each card has waited, by the stamp it waits since. */
const waited = computed<Record<string, string>>((before) => keepSame(before, Object.fromEntries([...[...props.fold.yours, ...props.fold.held].flatMap(shownOf), ...props.fold.others.flatMap((o) => o.cards)].map((w) => [w.since, boardWaitSince(w.since, props.clock(), tongue.value)]))));
const late = (w: BoardWaiting) => tileLate(w.late_by, tongue.value);
const label = (w: BoardWaiting) => [w.title, `#${w.card}`, waited.value[w.since], late(w)?.text].filter(Boolean).join(", ");
</script>

<template>
  <p v-if="fold.read === 'loading'" class="board-none" data-test="board-awaiting-loading">{{ t('board.awaiting.loading') }}</p>
  <template v-else>
    <BaseNotice v-if="fold.read === 'failed'" tone="bad" data-test="board-awaiting-failed">{{ t('board.awaiting.failed') }}</BaseNotice>
    <p v-if="fold.paused" class="board-none" data-test="board-awaiting-paused">{{ t('board.awaiting.paused') }}</p>
    <div v-else-if="fold.yours.length" class="board-awaiting" data-test="board-awaiting">
      <h3 class="board-line__heading" data-test="board-awaiting-yours">{{ t('board.awaiting.yours', { n: fold.count }) }}</h3>
      <section v-for="g in fold.yours" :key="g.reason" class="board-awaiting__group" :data-test="`board-awaiting-${g.reason}`">
        <h4 class="board-awaiting__title"><UIcon v-if="g.icon" :name="g.icon" class="icon-s" aria-hidden="true" />{{ g.label }} <span class="num">{{ g.cards.length }}</span></h4>
        <ul class="board-awaiting__cards">
          <li v-for="w in shownOf(g)" :key="w.card">
            <NuxtLink :to="cardPath({ id: w.card })" class="board-awaiting__row" :aria-label="label(w)" :data-late="late(w)?.tone" :data-test="`board-awaiting-card-${w.card}`">
              <b>{{ w.title }}</b>
              <span class="board-awaiting__since"><span class="num">#{{ w.card }} · {{ waited[w.since] }}</span><small v-if="late(w)?.tone === 'calm'" class="board-awaiting__calm">{{ late(w)!.text }}</small><BasePill v-else-if="late(w)" :tone="late(w)!.tone as Tone" outline>{{ late(w)!.text }}</BasePill></span>
            </NuxtLink>
          </li>
        </ul>
        <button v-if="restOf(g)" type="button" class="board-awaiting__rest" :data-test="`board-awaiting-rest-${g.reason}`" @click="whole = [...whole, g.reason]">{{ t('board.awaiting.rest', { n: restOf(g) }) }}</button>
      </section>
    </div>
    <p v-else-if="fold.read === 'ok'" class="board-none board-awaiting__none" data-test="board-awaiting-none"><UIcon name="i-lucide-circle-check" class="icon-s" aria-hidden="true" /> {{ t('board.awaiting.none') }}</p>
    <div v-for="o in fold.others" :key="o.director" class="board-line" data-test="board-awaiting-others">
      <h3 class="board-line__heading">{{ o.label }}</h3>
      <ul class="board-line__cards">
        <li v-for="w in o.cards" :key="w.card"><NuxtLink :to="cardPath({ id: w.card })" class="board-link">{{ w.title }}</NuxtLink><small v-if="w.since">{{ waited[w.since] }}</small></li>
      </ul>
    </div>
    <div v-if="fold.held.length" class="board-line" data-test="board-line">
      <h3 class="board-line__heading">{{ t('board.awaiting.held', { n: fold.heldCount }) }}</h3>
      <section v-for="g in fold.held" :key="g.reason" class="board-line__group" :data-reason="g.reason">
        <h4 class="board-line__title">{{ g.label }}</h4>
        <ul class="board-line__cards">
          <li v-for="w in shownOf(g)" :key="w.card">
            <span v-if="w.rank" class="num">{{ t('board.line.rank', { rank: w.rank }) }}</span>
            <NuxtLink :to="cardPath({ id: w.card })" class="board-link">{{ w.title }}</NuxtLink>
            <small v-if="w.since">{{ waited[w.since] }}</small>
          </li>
        </ul>
        <button v-if="restOf(g)" type="button" class="board-awaiting__rest" :data-test="`board-awaiting-rest-${g.reason}`" @click="whole = [...whole, g.reason]">{{ t('board.awaiting.rest', { n: restOf(g) }) }}</button>
      </section>
    </div>
  </template>
</template>
