<script setup lang="ts">
// The frame of a board's Delivered tab (ADR 0111): what it is waiting for, why it has nothing, or its clusters. The brick said which cards are
// delivered and in which order; this draws them. Presenter.

// `delivered` is what is drawn (narrowed by the filters); `whole` is everything delivered, which the filters count against.
const props = defineProps<{ delivered: BoardDelivered | null; failure: string; filtered: boolean; shape: DeliveredShape; whole?: BoardDelivered | null; filter?: DeliveredFilter; axis?: boolean; lens?: "closed" | "reading" | "unanswered" | "ready" }>();
defineEmits<{ clear: []; shape: [DeliveredShape]; filter: [filter: DeliveredFilter]; axis: [on: boolean]; lens: [] }>();
const SHAPES = [{ id: "network", label: tk("board.delivered.shape.network") }, { id: "islands", label: tk("board.delivered.shape.islands") }] as const;
const tongue = useTongue();
const { zone } = useFormat();
const options = computed(() => (props.whole && props.filter ? deliveredOptions(props.whole, props.filter, zone.value, tongue.value) : null));
const days = computed(() => (props.whole && props.filter ? deliveredDays(props.whole, zone.value, props.filter) : []));
const tiles = computed(() => (props.delivered ? deliveredTiles(props.delivered, tongue.value) : []));
</script>

<template>
  <BoardDeliveredFilters v-if="!failure && options && whole && filter" :filter="filter" :options="options" :days="days" :shown="delivered?.total ?? 0" :total="whole.total" :lens="lens" @change="$emit('filter', $event)" @lens="$emit('lens')" />
  <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-delivered-failure">{{ failure }}</BaseNotice>
  <BaseEmpty v-else-if="!delivered" data-test="board-delivered-reading">{{ $t('board.delivered.reading') }}</BaseEmpty>
  <BaseEmpty v-else-if="!tiles.length" data-test="board-delivered-empty">
    {{ filtered ? $t('board.delivered.emptyFilter') : $t('board.delivered.empty') }}
    <button v-if="filtered" type="button" class="board-recruits__link" data-test="board-delivered-clear" @click="$emit('clear')">{{ $t('board.delivered.clear') }}</button>
  </BaseEmpty>
  <template v-else>
    <div class="delivered-shapes" role="group" :aria-label="$t('board.delivered.shape.label')" data-test="delivered-shapes">
      <button v-for="s in SHAPES" :key="s.id" type="button" class="delivered-shapes__choice" :aria-pressed="shape === s.id" data-test="delivered-shape" @click="$emit('shape', s.id)">{{ tongue.label(s.label) }}</button>
      <button v-if="shape === 'network'" type="button" class="delivered-shapes__choice" :aria-pressed="!!axis" data-test="delivered-axis" @click="$emit('axis', !axis)">{{ $t('board.delivered.release.axis') }}</button>
    </div>
    <BoardDeliveredNetwork v-if="shape === 'network'" :delivered="delivered" :axis="axis && lens === 'ready'" />
    <BoardDeliveredIslands v-else :tiles="tiles" />
  </template>
</template>
