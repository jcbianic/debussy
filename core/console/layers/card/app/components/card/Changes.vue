<script setup lang="ts">
// What a card's branch changed, in two columns: its files stacked on the left, the diff of the open one on the right. Nothing read yet says so,
// and so does a failed read; a card with no branch has nothing to review (`branch` empty). The orchestrator holds the open file (`selected`); this draws it and emits `select`.
import type { CardChange } from "../../utils/cards";

defineProps<{ files: readonly CardChange[] | null; selected?: CardChange | null; branch?: string | null; busy?: boolean; failure?: string }>();
const emit = defineEmits<{ select: [key: string] }>();
</script>

<template>
  <div class="card-changes" data-test="card-changes">
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-unplug">{{ failure }}</BaseNotice>
    <BaseEmpty v-else-if="!files">{{ busy ? "Lecture du diff…" : "Le diff n'est pas lu." }}</BaseEmpty>
    <BaseEmpty v-else-if="branch === ''">Pas de branche : rien à relire.</BaseEmpty>
    <BaseEmpty v-else-if="!files.length">Aucun fichier modifié sur la branche.</BaseEmpty>
    <div v-else class="card-changes__cols">
      <CardChangeFiles :files="files" :selected="selected ?? files[0] ?? null" @select="(k) => emit('select', k)" />
      <CardChangeDiff v-if="selected ?? files[0]" :file="(selected ?? files[0])!" />
    </div>
  </div>
</template>
