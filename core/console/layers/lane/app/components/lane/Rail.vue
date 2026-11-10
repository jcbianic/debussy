<script setup lang="ts">
// A lane's rail: where it can go (the states its board offers it, those it refuses greyed out with their reason: BaseMoves), and archiving
// it (BaseArchive: two steps, with the reason it is archived for, if the Director gives one); archived, a lane says that its state no
// longer changes. Presenter: it takes the lane's detail, which the brick computed (its moves, whether it is archived), and emits what the
// Director asked for.
import type { LaneDetail } from "../../utils/lanes";

defineProps<{ detail: LaneDetail; busy: boolean; failure: string }>();
const emit = defineEmits<{ state: [to: string]; archive: [reason: string] }>();
</script>

<template>
  <BaseFold title="État" icon="i-lucide-milestone">
    <p v-if="detail.lane.archived_at" class="rail-note" data-test="lane-frozen">Archivée : son état ne change plus.</p>
    <BaseMoves v-else-if="detail.moves.length" :moves="detail.moves" :busy="busy" data-test="lane-move" @move="(to) => emit('state', to)" />
    <p v-else class="rail-note" data-test="lane-stuck">Aucun déplacement n'est proposé.</p>
  </BaseFold>
  <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
  <BaseArchive v-if="!detail.lane.archived_at" :busy="busy" ask-reason="Pourquoi ? (facultatif)" @archive="(reason) => emit('archive', reason)" />
</template>
