<script setup lang="ts">
// « Relèves » of a stage steward's panel: a thread of reliefs, one under the other, the latest first (the brick orders them and says what each had in hand).
// A relief's head: #n, its span, how many cards; its cards as chips that wrap (mark, number, relay « 6→ » received from relief 6, « →7 » passed to 7). The relief at
// work is unfolded, a card a line with its outcome, the time of its notice and its relay, and a link to its session; the others unfold on click. Nothing born yet:
// an empty box that says so. Presenter: its only state is which reliefs were turned over.
import type { BoardReliefOf, BoardStewardState } from "../../utils/boardStewards";

const props = defineProps<{ reliefs: BoardReliefOf[]; reliefsOut: number; agents: BoardStewardState["agents"]; states: { id: string; label: string }[]; now: number }>();
const { t } = useI18n();
const tongue = useTongue();
const { zone, hour } = useFormat();
const label = (state: string) => props.states.find((s) => s.id === state)?.label ?? state;
const keyOf = (r: BoardReliefOf) => r.assignment || "unknown";
const turned = ref<string[]>([]);
const all = ref(false);
const thread = computed(() => boardReliefRows(props.reliefs, zone.value, all.value, props.reliefsOut).rows);
const dayText = (day: string) => dayLabel(day, props.now, zone.value, tongue.value);
const atWork = (r: BoardReliefOf) => r.n > 0 && !r.ended_at;
const isOpen = (r: BoardReliefOf) => atWork(r) !== turned.value.includes(keyOf(r));
const toggle = (r: BoardReliefOf) => { turned.value = isOpen(r) === atWork(r) ? [...turned.value, keyOf(r)] : turned.value.filter((k) => k !== keyOf(r)); };
const sessionOf = (r: BoardReliefOf) => props.agents.find((a) => a.key === r.assignment)?.current ?? null;
const title = (h: BoardReliefOf["cards"][number]) => boardReliefChipTitle(h, label, zone.value, tongue.value);
const mark = (r: BoardReliefOf, h: BoardReliefOf["cards"][number]) => boardReliefMark(h, r.live);
</script>

<template>
  <ul v-if="reliefs.length" class="reliefs" data-test="reliefs">
    <template v-for="row in thread" :key="row.kind === 'relief' ? keyOf(row.relief) : row.kind === 'day' ? `day:${row.day}` : row.kind">
    <li v-if="row.kind === 'day'" class="relief-day" data-test="relief-day">{{ dayText(row.day) }}</li>
    <li v-else-if="row.kind === 'older'" class="reliefs__foot">
      <button type="button" class="reliefs__more" data-test="reliefs-older" @click="all = true"><UIcon name="i-lucide-chevron-down" class="icon-s" />{{ t('board.reliefs.older', { n: row.n }, row.n) }}</button>
    </li>
    <li v-else-if="row.kind === 'out'" class="reliefs__foot reliefs__out" data-test="reliefs-out"><UIcon name="i-lucide-info" class="icon-s" />{{ t('board.reliefs.out', { n: row.n }, row.n) }}</li>
    <li v-else class="relief" :data-live="atWork(row.relief) ? '' : undefined" :data-open="isOpen(row.relief) ? '' : undefined" :data-unknown="row.relief.n ? undefined : ''" data-test="relief">
      <template v-for="r in [row.relief]" :key="keyOf(r)">
      <span class="relief__node" aria-hidden="true" />
      <button type="button" class="relief__head" :aria-expanded="isOpen(r) ? 'true' : 'false'" data-test="relief-head" @click="toggle(r)">
        <span v-if="r.n" class="relief__n" data-test="relief-n">#{{ r.n }}</span>
        <span v-else class="relief__n relief__unknown" data-test="relief-n"><UIcon name="i-lucide-history" class="icon-s" data-test="relief-unknown-icon" />{{ t('board.reliefs.unknown') }}<small>· {{ t('board.reliefs.unknownHint') }}</small></span>
        <span v-if="r.n" class="relief__when">{{ boardReliefSpan(r, zone) }}</span>
        <span class="relief__right">
          <span class="relief__count">{{ t('board.reliefs.cards', { n: r.cards.length }, r.cards.length) }}</span>
          <UIcon name="i-lucide-chevron-right" class="icon-s relief__chev" />
        </span>
      </button>
      <ul v-if="!isOpen(r)" class="chips" data-test="relief-chips">
        <li v-for="h in r.cards" :key="h.card">
          <NuxtLink :to="cardPath({ id: h.card })" class="chip" :data-mark="mark(r, h)" :title="title(h)" data-test="relief-chip">
            <UIcon :name="BOARD_RELIEF_ICON[mark(r, h)]" class="icon-s" />
            <small v-if="h.came_from" class="chip__hand">{{ h.came_from }}→</small>{{ h.card }}<small v-if="h.passed_to" class="chip__hand">→{{ h.passed_to }}</small>
          </NuxtLink>
        </li>
      </ul>
      <div v-else class="relief__open">
        <ul class="crows" data-test="relief-rows">
          <li v-for="h in r.cards" :key="h.card">
            <NuxtLink :to="cardPath({ id: h.card })" class="crow" :data-mark="mark(r, h)" :title="title(h)" data-test="relief-row">
              <UIcon :name="BOARD_RELIEF_ICON[mark(r, h)]" class="icon-s" />
              <span class="crow__n">{{ h.card }}</span><span class="crow__t">{{ h.title }}</span>
              <small><b>{{ boardIssue(h, label, tongue).label }}</b> · {{ t('board.stewards.queue.toldAt', { at: hour(h.at) }) }}<template v-if="h.came_from"> · {{ t('board.reliefs.from', { n: h.came_from }) }}</template><template v-else-if="h.passed_to"> · {{ t('board.reliefs.to', { n: h.passed_to }) }}</template></small>
            </NuxtLink>
          </li>
        </ul>
        <p v-if="sessionOf(r)" class="relief__session" data-test="relief-session"><UIcon name="i-lucide-external-link" class="icon-s" />{{ t('board.now.session') }} <SessionLink :session="sessionOf(r)!" /></p>
      </div>
      </template>
    </li>
    </template>
  </ul>
  <div v-else class="reliefs-empty" data-test="reliefs-empty">
    <UIcon name="i-lucide-sparkles" class="icon-s" />
    <p>{{ t('board.reliefs.none') }}<small>{{ t('board.reliefs.noneHint') }}</small></p>
  </div>
</template>
