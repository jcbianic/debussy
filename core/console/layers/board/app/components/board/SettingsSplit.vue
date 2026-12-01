<script setup lang="ts">
// The section Découpe: the type a split gives its card (`[split] parent`), by its label, on its line; when the file says none, that a split card keeps its type, and the grammar the file would say
// to give one (an example, with the first type of the board). Presenter.
import type { BoardFamily } from "../../utils/boardSettings";
import type { BoardView } from "../../utils/boards";

const props = defineProps<{ family: BoardFamily; board: Pick<BoardView, "split_parent" | "types">; places: Record<string, number> | null; linked: boolean }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const parent = computed(() => props.board.types.find((x) => x.id === props.board.split_parent)?.label || props.board.split_parent);
const example = computed(() => `[split]\nparent = "${props.board.types[0]?.id ?? "feature"}"`);
</script>

<template>
  <dl v-if="family.count" class="board-settings__rows">
    <BoardSetting data-key="split.parent" :label="t('board.settings.split.parent')" :value="parent" source="file" :line="boardLine(places, 'split.parent')" :linked="linked" @reveal="(l) => $emit('reveal', l)" />
  </dl>
  <template v-else>
    <BoardSettingsSection :family="family" :linked="linked" />
    <p class="board-settings__hint">{{ t("board.settings.split.example") }}</p>
    <pre class="board-example" data-test="board-split-example">{{ example }}</pre>
  </template>
</template>
