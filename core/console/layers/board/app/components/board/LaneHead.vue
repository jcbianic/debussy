<script setup lang="ts">
// The head of a board's lane, one a lot (card 597), drawn in the slot `lane` of BaseColumns: the button that folds it, the lot's name (« Sans lot » for the lane of no lot),
// « atterri » when the lot has landed, its goal on one line (whole in its `title`), the cards it counts and, folded, how many of them are owed to the Director. Presenter:
// it emits `fold` and `talk`; the page keeps the folds and the panel (card 637). `lot` is the bandeau's chip of that lot, absent for the lane of no lot.
import type { Lane } from "../../../../../app/utils/columnOrder";
import type { BoardLot } from "../../utils/boardLots";

defineProps<{ lane: Lane; lot?: BoardLot; talking?: boolean }>();
defineEmits<{ fold: []; talk: [lot: string] }>();
const { t } = useI18n();
</script>

<template>
  <div class="lane-head" :data-landed="lane.landed || undefined">
    <button type="button" class="lane-head__fold" :aria-expanded="!lane.folded" :aria-label="lane.folded ? t('board.lanes.unfold') : t('board.lanes.fold')" :title="lane.folded ? t('board.lanes.unfold') : t('board.lanes.fold')" data-test="lane-fold" @click="$emit('fold')">
      <UIcon :name="lane.folded ? 'i-lucide-chevron-right' : 'i-lucide-chevron-down'" class="icon-s" />
    </button>
    <b class="lane-head__name" data-test="lane-name">{{ lane.lot || t('board.lanes.none') }}</b>
    <BoardLotTalkButton v-if="lane.lot" :lot="lane.lot" :open="!!talking" @talk="$emit('talk', $event)" />
    <small v-if="lane.landed" class="lane-head__landed" data-test="lane-landed">{{ t('board.lanes.landed') }}</small>
    <span class="lane-head__goal" :title="lot?.goal || t('board.lanes.noneGoal')" data-test="lane-goal">{{ lot?.goal || t('board.lanes.noneGoal') }}</span>
    <span v-if="lane.folded && lane.owed > 0" class="lane-head__owed" data-test="lane-owed">{{ t('board.lanes.owed', { n: lane.owed }) }}</span>
    <span class="lane-head__count num" data-test="lane-count">{{ t('board.lanes.count', { n: lane.count }) }}</span>
  </div>
</template>
