<script setup lang="ts">
// The board's repositories (its file's, or the instance's Product; the former key to migrate said) and the clone of each on this machine: where it is,
// whether it is made, a way to designate another path (empty: Debussy's) and a way to make it; none for a post's board, which the core refuses a
// repository (ADR 0051). Presenter: the page holds the paths typed (v-model:paths, by repository) and acts.
import type { BoardClone, BoardView } from "../../utils/boards";

const props = defineProps<{ board: BoardView; clones: BoardClone[]; busy: boolean; failure: string }>();
const paths = defineModel<Record<string, string>>("paths", { required: true });
defineEmits<{ designate: [repository: string]; clone: [repository: string] }>();
const facts = computed(() => [
  ...boardRepositoryFacts(props.board),
  ...props.clones.map((c) => ({ label: props.clones.length > 1 ? `Clone ${c.repository}` : "Clone", value: c.path, mono: true })),
]);
const type = (repository: string, value: string | number) => { paths.value = { ...paths.value, [repository]: String(value) }; };
</script>

<template>
  <BaseFold v-if="!boardIsPost(board)" title="Dépôt" icon="i-lucide-git-branch">
    <BaseFacts :facts="facts" data-test="board-repository" />
    <BaseNotice v-if="board.migration" tone="warn" icon="i-lucide-triangle-alert" data-test="board-migration">
      Son fichier dit encore <code>repository</code> dans <code>[board]</code> : à migrer. Écrivez à la place :
      <pre>{{ board.migration }}</pre>
    </BaseNotice>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-clone-error">{{ failure }}</BaseNotice>
    <div v-for="c in clones" :key="c.repository" class="form-stack" data-test="board-clone-block" :data-repository="c.repository">
      <p v-if="clones.length > 1"><b>{{ c.repository }}</b></p>
      <p class="board-none" data-test="board-clone">{{ boardCloneText(c) }}</p>
      <div v-if="!c.present && c.path && board.repositories.some((r) => r.id === c.repository)">
        <UButton icon="i-lucide-git-branch" label="Cloner" size="sm" :loading="busy" data-test="board-clone-make" @click="$emit('clone', c.repository)" />
      </div>
      <form class="form-stack" @submit.prevent="$emit('designate', c.repository)">
        <UFormField label="Désigner un chemin" help="absolu ; vide : celui de Debussy, dans le runtime de l'instance">
          <UInput :model-value="paths[c.repository] ?? ''" size="sm" class="field-wide" placeholder="/chemin/du/clone" data-test="board-clone-path" @update:model-value="(v) => type(c.repository, v)" />
        </UFormField>
        <div><UButton type="submit" size="sm" color="neutral" variant="outline" label="Désigner" :loading="busy" data-test="board-clone-designate" /></div>
      </form>
    </div>
  </BaseFold>
</template>
