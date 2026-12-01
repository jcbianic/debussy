<script setup lang="ts">
// The section Veille: who watches the cards that stand still and how (ADR 0046): the post of the Task Stewards (by the holder's name, a link to its page), the minutes a card must
// have stood still (`stalled`), the cards each keeps at most (`pool`) and the times a card is told before the Director is asked (`tries`), each as the view says it (its default is the
// view's, never the console's), with its line or « par défaut ». Presenter.
import type { BoardView } from "../../utils/boards";

const props = defineProps<{ board: Pick<BoardView, "watch">; places: Record<string, number> | null; linked: boolean }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const line = (key: string) => boardLine(props.places, `watch.${key}`);
</script>

<template>
  <dl v-if="board.watch" class="board-settings__rows">
    <BoardSetting data-key="watch.steward" :label="t('board.settings.watch.steward')" source="file" :line="line('steward')" :linked="linked" @reveal="(l) => $emit('reveal', l)">
      <NuxtLink :to="agentPath(board.watch.steward.agent)" class="board-link">{{ board.watch.steward.agent_name }}</NuxtLink>
    </BoardSetting>
    <BoardSetting data-key="watch.stalled" :label="t('board.settings.watch.stalled')" :value="t('board.settings.minutes', { n: board.watch.stalled })" source="file" :line="line('stalled')" :linked="linked" @reveal="(l) => $emit('reveal', l)" />
    <BoardSetting data-key="watch.pool" :label="t('board.settings.watch.pool')" :value="String(board.watch.pool)" source="file" :line="line('pool')" :linked="linked" @reveal="(l) => $emit('reveal', l)" />
    <BoardSetting data-key="watch.tries" :label="t('board.settings.watch.tries')" :value="String(board.watch.tries)" source="file" :line="line('tries')" :linked="linked" @reveal="(l) => $emit('reveal', l)" />
  </dl>
</template>
