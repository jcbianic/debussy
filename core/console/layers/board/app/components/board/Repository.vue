<script setup lang="ts">
// The board's repository (its own, or the instance's Product) and its clone on this machine: where it is, whether it is made, a way to
// designate another path (empty: Debussy's) and a way to make it; none for a post's board, which the core refuses a repository (ADR 0051). Presenter: the page holds the path (v-model) and acts.
import type { BoardClone, BoardView } from "../../utils/boards";

const props = defineProps<{ board: BoardView; clone: BoardClone; busy: boolean; failure: string }>();
const path = defineModel<string>("path", { required: true });
defineEmits<{ designate: []; clone: [] }>();
const facts = computed(() => [
  { label: "Dépôt", value: boardRepositoryText(props.board), mono: !!props.board.repository },
  { label: "Clone", value: props.clone.path, mono: true },
]);
</script>

<template>
  <BaseFold v-if="!boardIsPost(board)" title="Dépôt" icon="i-lucide-git-branch">
    <BaseFacts :facts="facts" data-test="board-repository" />
    <p class="board-none" data-test="board-clone">{{ boardCloneText(clone) }}</p>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-clone-error">{{ failure }}</BaseNotice>
    <div v-if="!clone.present && clone.path && board.repository">
      <UButton icon="i-lucide-git-branch" label="Cloner" size="sm" :loading="busy" data-test="board-clone-make" @click="$emit('clone')" />
    </div>
    <form class="form-stack" @submit.prevent="$emit('designate')">
      <UFormField label="Désigner un chemin" help="absolu ; vide : celui de Debussy, dans le runtime de l'instance">
        <UInput v-model="path" size="sm" class="field-wide" placeholder="/chemin/du/clone" data-test="board-clone-path" />
      </UFormField>
      <div><UButton type="submit" size="sm" color="neutral" variant="outline" label="Désigner" :loading="busy" data-test="board-clone-designate" /></div>
    </form>
  </BaseFold>
</template>
