<script setup lang="ts">
// `docked`: a column beside the content with no veil, so that what the page draws stays within reach. `opener` (the id of the button that opened it) takes the focus back once
// closed (card 637): a column has nothing that would do it, and a drawer hands it over once it has slid out, over ours unless prevented.
const props = defineProps<{ title: string; docked: boolean; opener?: string }>();
const open = defineModel<boolean>("open", { required: true });
const place = underHead();
const back = () => document.getElementById(props.opener ?? "")?.focus({ preventScroll: true });
watch(open, async (now, was) => {
  if (now || !was || !props.docked || !props.opener) return;
  await nextTick();
  back();
});
const content = computed(() => (props.opener ? { onCloseAutoFocus: (e: Event) => { e.preventDefault(); back(); } } : undefined));
</script>

<template>
  <aside v-if="docked && open" ref="place" class="board-talk board-talk--docked" :aria-label="title" data-test="board-talk-docked">
    <slot :close="() => (open = false)" />
  </aside>
  <USlideover v-else-if="!docked" v-model:open="open" :title="title" :content="content" :ui="{ content: 'board-talk' }">
    <template #content="{ close }"><slot :close="close" /></template>
  </USlideover>
</template>
