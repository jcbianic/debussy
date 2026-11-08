<script setup lang="ts">
// Le dépôt du board (le sien, ou le Product de l'instance) et son clone sur cette machine : où il est, s'il est fait, de quoi désigner
// un autre chemin (vide : celui de Debussy) et de quoi le cloner. Présentateur : la page tient le chemin (v-model) et agit.
import type { BoardClone, BoardView } from "../../utils/boards";

defineProps<{ board: BoardView; clone: BoardClone; busy: boolean; failure: string }>();
const path = defineModel<string>("path", { required: true });
defineEmits<{ designate: []; clone: [] }>();
</script>

<template>
  <BaseFold title="Dépôt">
    <BaseFacts :facts="[{ label: 'Dépôt', value: boardRepositoryText(board), mono: !!board.repository }, { label: 'Clone', value: clone.path, mono: true }]" data-test="board-repository" />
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
