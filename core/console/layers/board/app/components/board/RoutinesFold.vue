<script setup lang="ts">
import type { BoardRoutine } from "../../utils/boardRoutines";

const props = defineProps<{ board: string; routines: BoardRoutine[]; clock: () => number; busy: boolean; failure: string; chosen?: string }>();
defineEmits<{ open: [id: string]; run: [id: string]; switch: [id: string, on: boolean] }>();
const { t } = useI18n();
const blocked = computed(() => boardRoutinesBlocked(props.routines));
</script>

<template>
  <BaseFold name="board-page-routines" :title="t('board.page.routines')" icon="i-lucide-repeat" :count="blocked || undefined" tone="warn" :count-label="t('board.routines.blocked', blocked)">
    <BoardRoutines :board="board" :routines="routines" :clock="clock" :busy="busy" :failure="failure" :chosen="chosen" @open="(id) => $emit('open', id)" @run="(id) => $emit('run', id)" @switch="(id, on) => $emit('switch', id, on)" />
  </BaseFold>
</template>
