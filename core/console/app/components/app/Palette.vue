<script setup lang="ts">
// The palette (ADR 0031): every command of the moment, grouped (this page's, where to go, the console's), searched by their label, each
// with its shortcut: the way to go anywhere, and the keyboard's help. A presenter: it emits the command chosen (`run`) and closes.
const props = defineProps<{ commands: readonly BoundCommand[] }>();
const open = defineModel<boolean>("open", { required: true });
const emit = defineEmits<{ run: [id: string] }>();
const tongue = useTongue();
const groups = computed(() => paletteGroups(props.commands, tongue.value));
// A command chosen keeps the focus where it puts it (the page's search), instead of the focus going back where it was before.
let ran = false;
const content = { onCloseAutoFocus: (e: Event) => { if (ran) e.preventDefault(); ran = false; } };

function choose(item: Record<string, unknown> | undefined) {
  const id = item?.id;
  if (typeof id !== "string") return;
  ran = true;
  open.value = false;
  emit("run", id);
}
</script>

<template>
  <UModal v-model:open="open" :content="content" :title="$t('shell.palette.title')" :description="$t('shell.palette.description')">
    <template #content>
      <UCommandPalette :groups="groups" :placeholder="$t('shell.palette.placeholder')" close data-test="palette" @update:model-value="choose" @update:open="open = $event">
        <template #empty>{{ $t('shell.palette.empty') }}</template>
      </UCommandPalette>
    </template>
  </UModal>
</template>
