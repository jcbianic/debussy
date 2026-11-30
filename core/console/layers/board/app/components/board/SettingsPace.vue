<script setup lang="ts">
// The section Presets (the pace): what this machine holds of the board's pace (its capacity, its pause, the preset applied and whether a setting it names has moved since), each read in the
// view and each leading to the board's page, where it is set; then the presets the file declares (their id and their label, the contents are the pace of a later card), each on its line. Presenter.
import type { BoardView } from "../../utils/boards";

const props = defineProps<{ board: Pick<BoardView, "id" | "capacity" | "paused" | "preset" | "modified" | "presets">; places: Record<string, number> | null; linked: boolean }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const label = useLabel();
const to = computed(() => boardPath(props.board.id));
const applied = computed(() => props.board.presets.find((p) => p.id === props.board.preset)?.label ?? props.board.preset);
const line = (i: number, key: string) => boardLine(props.places, `presets[${i}].${key}`);
const none = computed(() => label(BOARD_FAMILIES.find((f) => f.id === "presets")!.none));
</script>

<template>
  <dl class="board-settings__rows">
    <BoardSetting data-test="board-pace-capacity" :label="t('board.settings.pace.capacity')" :value="board.capacity ? t('board.settings.pace.cards', { n: board.capacity }) : t('board.settings.pace.noLimit')" source="machine" :to="to" />
    <BoardSetting data-test="board-pace-paused" :label="t('board.settings.pace.paused')" :value="board.paused ? t('board.settings.pace.pausedOn') : t('board.settings.pace.pausedOff')" source="machine" :to="to" />
    <BoardSetting data-test="board-pace-preset" :label="t('board.settings.pace.preset')" :value="board.preset ? `${applied}${board.modified ? ` · ${t('board.settings.pace.modified')}` : ''}` : t('board.settings.pace.noPreset')" source="machine" :to="to" />
  </dl>
  <p v-if="!board.presets.length" class="board-settings__none" data-test="board-pace-presets-none">{{ none }}</p>
  <ul v-else class="board-settings__entries">
    <li v-for="(p, i) in board.presets" :key="p.id" class="board-settings__entry" data-test="board-pace-preset-item">
      <dl class="board-settings__rows">
        <BoardSetting data-key="presets.id" :label="t('board.settings.pace.presetId')" :value="p.id" source="file" :line="line(i, 'id')" :linked="linked" @reveal="(l) => $emit('reveal', l)" />
        <BoardSetting data-key="presets.label" :label="t('board.settings.pace.presetLabel')" :value="p.label" source="file" :line="line(i, 'label')" :linked="linked" @reveal="(l) => $emit('reveal', l)" />
      </dl>
    </li>
  </ul>
</template>
