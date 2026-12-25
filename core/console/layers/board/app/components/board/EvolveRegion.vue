<script setup lang="ts">
// Around a board's « ⋯ » menu (card 669): it hands the menu what it draws (the slot) and holds the dialog.
const props = defineProps<{ id: string; name: string; post: boolean }>();
const e = useBoardEvolve(() => props.id, () => !props.post);
const { open, message, files, busy, failure, target } = e.dialog;
</script>

<template>
  <slot :evolution="e.evolution.value" :opened="e.opened" :begin="e.begin" />
  <BaseAskEvolutionDialog v-if="e.evolution.value" v-model:open="open" v-model:message="message" v-model:files="files" :from="`board:${id}`" :from-name="name" :target="target" :busy="busy" :failure="failure" @asked="e.dialog.submit">
    <BoardEvolveOpen :requests="e.requests.value" />
  </BaseAskEvolutionDialog>
</template>
