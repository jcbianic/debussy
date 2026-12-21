<script setup lang="ts">
import type { BoardFamily } from "../../utils/boardSettings";

const props = defineProps<{ family: BoardFamily; linked: boolean }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const label = useLabel();
const none = computed(() => label(BOARD_FAMILIES.find((f) => f.id === props.family.id)!.none));
const lines = computed(() => (props.family.entries.length ? props.family.entries : props.family.line ? [props.family.line] : []));
</script>

<template>
  <p v-if="family.count === 0 && family.status === 'unchecked'" class="board-settings__none" data-test="board-settings-none"><b>{{ t("board.settings.status.unchecked") }}</b> : {{ t("board.settings.unchecked") }}</p>
  <p v-else-if="family.count === 0" class="board-settings__none" data-test="board-settings-none"><b>{{ t("board.settings.undeclared") }}</b> {{ none }}</p>
  <ul v-else-if="lines.length" class="board-settings__lines">
    <li v-for="(line, i) in lines" :key="i" class="num">
      <button v-if="linked" type="button" class="board-link" data-test="board-settings-reveal" @click="$emit('reveal', line)">{{ t("board.settings.line", { line }) }}</button>
      <span v-else>{{ t("board.settings.line", { line }) }}</span>
    </li>
  </ul>
</template>
