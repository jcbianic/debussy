<script setup lang="ts">
const props = withDefaults(defineProps<{ commands: readonly BoundCommand[]; cards?: readonly FoundCard[]; answered?: boolean }>(), { cards: () => [], answered: false });
const open = defineModel<boolean>("open", { required: true });
const term = defineModel<string>("searchTerm", { default: "" });
const emit = defineEmits<{ run: [id: string]; open: [card: number] }>();
const tongue = useTongue();
const groups = computed(() => paletteGroups(props.commands, tongue.value, props.cards));
// A command chosen keeps the focus where it puts it (the page's search), instead of the focus going back where it was before.
let ran = false;
const content = { onCloseAutoFocus: (e: Event) => { if (ran) e.preventDefault(); ran = false; } };

function choose(item: Record<string, unknown> | undefined) {
  const id = item?.id;
  if (typeof id !== "string") return;
  ran = true;
  open.value = false;
  if (typeof item?.card === "number") emit("open", item.card);
  else emit("run", id);
}
</script>

<template>
  <UModal v-model:open="open" :content="content" :title="$t('shell.palette.title')" :description="$t('shell.palette.description')">
    <template #content>
      <UCommandPalette v-model:search-term="term" :groups="groups" :placeholder="$t('shell.palette.placeholder')" close data-test="palette" @update:model-value="choose" @update:open="open = $event">
        <template #empty><template v-if="answered">{{ $t('shell.palette.emptyCards') }}</template><template v-else>{{ $t('shell.palette.empty') }}</template></template>
      </UCommandPalette>
    </template>
  </UModal>
</template>
