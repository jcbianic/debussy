<script setup lang="ts">
// The frame of a board's Delivered tab (ADR 0111): what it is waiting for, why it has nothing, or its clusters. The brick said which cards are
// delivered and in which order; this draws them. Presenter.

// `delivered` is what is drawn (narrowed by the filters); `whole` is everything delivered, which the filters count against.
const props = defineProps<{ delivered: BoardDelivered | null; failure: string; filtered: boolean; whole?: BoardDelivered | null; filter?: DeliveredFilter }>();
defineEmits<{ clear: []; filter: [filter: DeliveredFilter] }>();
const tongue = useTongue();
const { zone } = useFormat();
const options = computed(() => (props.whole && props.filter ? deliveredOptions(props.whole, props.filter, zone.value, tongue.value) : null));
const days = computed(() => (props.whole && props.filter ? deliveredDays(props.whole, zone.value, props.filter) : []));
const tiles = computed(() => (props.delivered ? deliveredTiles(props.delivered, tongue.value) : []));
</script>

<template>
  <BoardDeliveredFilters v-if="!failure && options && whole && filter" :filter="filter" :options="options" :days="days" :shown="delivered?.total ?? 0" :total="whole.total" @change="$emit('filter', $event)" />
  <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-delivered-failure">{{ failure }}</BaseNotice>
  <BaseEmpty v-else-if="!delivered" data-test="board-delivered-reading">{{ $t('board.delivered.reading') }}</BaseEmpty>
  <BaseEmpty v-else-if="!tiles.length" data-test="board-delivered-empty">
    {{ filtered ? $t('board.delivered.emptyFilter') : $t('board.delivered.empty') }}
    <button v-if="filtered" type="button" class="board-recruits__link" data-test="board-delivered-clear" @click="$emit('clear')">{{ $t('board.delivered.clear') }}</button>
  </BaseEmpty>
  <BoardDeliveredIslands v-else :tiles="tiles" />
</template>
