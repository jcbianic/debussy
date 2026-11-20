<script setup lang="ts">
// Deleting a board: the confirmation that cannot be clicked through (the page's button, or its list's row, opens it). The dialog says what goes with the board
// (its cards, with their journals, deposits and files; its file; its sessions are archived, not destroyed), and asks for the
// board's name; its button stays disabled until the name typed is exactly the board's. Presenter: the page holds what is typed, reads
// what goes when the dialog opens and does the deleting (useBoardRemoval).
import type { BoardRemoval, BoardView } from "../../utils/boards";

const props = defineProps<{ board: Pick<BoardView, "id" | "name">; removal: BoardRemoval | null; busy: boolean; error: string }>();
const open = defineModel<boolean>("open", { required: true });
const typed = defineModel<string>("typed", { required: true });
const emit = defineEmits<{ confirm: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const ready = computed(() => canRemoveBoard(typed.value, props.board));
const submit = () => { if (ready.value) emit("confirm"); };
</script>

<template>
  <UModal v-model:open="open" :title="t('board.remove.title')">
    <template #body>
      <form class="form-stack" @submit.prevent="submit">
        <i18n-t keypath="board.remove.says" tag="p" data-test="board-remove-says">
          <template #name><strong>{{ board.name }}</strong></template>
          <template #cards>{{ removal ? boardRemovalText(removal, tongue) : t('board.remove.theirCards') }}</template>
        </i18n-t>
        <UFormField :label="t('board.remove.label', { name: board.name })">
          <UInput v-model="typed" class="field-wide" autocomplete="off" autofocus data-test="board-remove-name" />
        </UFormField>
        <UAlert v-if="error" color="error" variant="subtle" :title="error" />
        <UButton type="submit" :label="t('board.remove.confirm')" color="error" :loading="busy" :disabled="!ready" data-test="board-remove-confirm" />
      </form>
    </template>
  </UModal>
</template>
