<script setup lang="ts">
// The « Depuis une PR » tab of the arming dialog, whole (ADR 0104 D3, card 442): it takes the board's id and whether the dialog is open,
// reads (`useBoardArmPull`: the pull requests of a group, one by its address), arms, and tells `armed` so the page closes the dialog.
// The list and the address are on the left, the pull request seen before it is armed on the right.
const props = defineProps<{ board: string; open: boolean }>();
const emit = defineEmits<{ armed: [] }>();
const p = useBoardArmPull(() => props.board, () => props.open, () => emit("armed"));
</script>

<template>
  <form class="board-arm" @submit.prevent="p.arm">
    <BoardArmPull
      v-model:group="p.group.value" v-model:address="p.address.value" :groups="p.groups.value" :list="p.list.value" :reading="p.reading.busy.value" :list-failure="p.reading.failure.value"
      :address-failure="p.previewing.failure.value" :chosen="p.preview.value?.ref ?? ''" @read="p.read(true)" @look="p.look" @choose="p.choose"
    />
    <BoardArmPullPreview
      v-model:type="p.type.value" v-model:state="p.state.value" v-model:brief="p.brief.value" :entries="p.entries.value" :pull="p.preview.value" :previewing="p.previewing.busy.value" :types="p.types.value" :states="p.states.value"
      :busy="p.arming.busy.value" :error="p.arming.failure.value"
    />
  </form>
</template>
