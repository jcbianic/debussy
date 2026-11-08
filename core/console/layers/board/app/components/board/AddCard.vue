<script setup lang="ts">
// Poser une carte sur le board : un titre, et elle naît dans son premier état. Présentateur : la page la crée.
defineProps<{ busy: boolean }>();
const title = ref("");
const emit = defineEmits<{ add: [title: string] }>();
function submit() { if (title.value.trim()) { emit("add", title.value.trim()); title.value = ""; } }
</script>

<template>
  <form class="board-add" @submit.prevent="submit">
    <UInput v-model="title" size="sm" placeholder="Une nouvelle carte" aria-label="Titre de la nouvelle carte" data-test="board-add-title" />
    <UButton type="submit" size="sm" icon="i-lucide-plus" label="Poser" :loading="busy" :disabled="!title.trim()" data-test="board-add" />
  </form>
</template>
