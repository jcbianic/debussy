<script setup lang="ts">
// Around a board's « ⋯ » menu (card 669): it hands the menu what it draws (the slot) and holds the two dialogs.
const props = defineProps<{ id: string; name: string; post: boolean }>();
const e = useBoardEvolve(() => props.id, () => !props.post);
const { open, message, files, busy, failure, target } = e.dialog;
const { open: learning, message: remark, busy: sending, failure: refused } = e.learn;
const { last } = e;
</script>

<template>
  <slot :evolution="e.evolution.value" :opened="e.opened" :begin="e.begin" />
  <BaseAskEvolutionDialog v-if="e.evolution.value" v-model:open="open" v-model:message="message" v-model:files="files" :from="`board:${id}`" :from-name="name" :target="target" :busy="busy" :failure="failure" @asked="e.dialog.submit">
    <BoardEvolveOpen :requests="e.requests.value" />
  </BaseAskEvolutionDialog>
  <BoardLearn v-if="e.evolution.value" v-model:open="learning" v-model:last="last" v-model:message="remark" :ended="e.ended.value" :from="`board:${id}`" :from-name="name" :target="target" :busy="sending" :failure="refused" @submit="e.learn.submit">
    <BoardEvolveOpen :requests="e.requests.value" />
  </BoardLearn>
</template>
