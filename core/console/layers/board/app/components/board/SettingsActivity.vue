<script setup lang="ts">
// The section Activité: how the board weighs its cards' activity: what comes first when a card awaits the Director and its handler failed (`first`), and after how long a card
// that awaits the Director is late (`late`, 0: never), each as the view says it, with the line the file writes it on or « par défaut ». Presenter.
import type { BoardView } from "../../utils/boards";
import { tk } from "../../../../../app/utils/i18n.ts";

const props = defineProps<{ board: Pick<BoardView, "activity">; places: Record<string, number> | null; linked: boolean }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const label = useLabel();
const FIRST = { awaits: tk("board.settings.activity.words.awaits"), failed: tk("board.settings.activity.words.failed") } as const;
const first = computed(() => (props.board.activity.first in FIRST ? label(FIRST[props.board.activity.first as keyof typeof FIRST]) : props.board.activity.first));
const line = (key: string) => boardLine(props.places, `activity.${key}`);
</script>

<template>
  <dl class="board-settings__rows">
    <BoardSetting data-key="activity.first" :label="t('board.settings.activity.first')" :value="first" source="file" :line="line('first')" :linked="linked" @reveal="(l) => $emit('reveal', l)" />
    <BoardSetting data-key="activity.late" :label="t('board.settings.activity.late')" :value="board.activity.late ? t('board.settings.minutes', { n: board.activity.late }) : t('board.settings.activity.never')" source="file" :line="line('late')" :linked="linked" @reveal="(l) => $emit('reveal', l)" />
  </dl>
</template>
