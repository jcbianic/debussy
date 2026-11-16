<script setup lang="ts">
// Deleting a board: the confirmation that cannot be clicked through (the page's button, or its list's row, opens it). The dialog says what goes with the board
// (its cards and its lanes, with their journals, deposits and files; its file; its sessions are archived, not destroyed), and asks for the
// board's name; its button stays disabled until the name typed is exactly the board's. Presenter: the page holds what is typed, reads
// what goes when the dialog opens and does the deleting (useBoardRemoval).
import type { BoardRemoval, BoardView } from "../../utils/boards";

const props = defineProps<{ board: Pick<BoardView, "id" | "name">; removal: BoardRemoval | null; busy: boolean; error: string }>();
const open = defineModel<boolean>("open", { required: true });
const typed = defineModel<string>("typed", { required: true });
const emit = defineEmits<{ confirm: [] }>();
const ready = computed(() => canRemoveBoard(typed.value, props.board));
const submit = () => { if (ready.value) emit("confirm"); };
</script>

<template>
  <UModal v-model:open="open" title="Supprimer le board">
    <template #body>
      <form class="form-stack" @submit.prevent="submit">
        <p data-test="board-remove-says">
          Supprimer <strong>{{ board.name }}</strong> emporte <template v-if="removal">{{ boardRemovalText(removal) }}</template><template v-else>ses cartes et ses lanes</template>,
          avec journaux, dépôts et fichiers, puis le fichier du board et les requêtes de son Board Master. Ses sessions sont archivées. Cela ne se défait pas.
        </p>
        <UFormField :label="`Tapez le nom du board pour confirmer : ${board.name}`">
          <UInput v-model="typed" class="field-wide" autocomplete="off" autofocus data-test="board-remove-name" />
        </UFormField>
        <UAlert v-if="error" color="error" variant="subtle" :title="error" />
        <UButton type="submit" label="Supprimer pour de bon" color="error" :loading="busy" :disabled="!ready" data-test="board-remove-confirm" />
      </form>
    </template>
  </UModal>
</template>
