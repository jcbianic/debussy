<script setup lang="ts">
// The palette (ADR 0031): every command of the moment, grouped (this page's, where to go, the console's), searched by their label, each
// with its shortcut: the way to go anywhere, and the keyboard's help. A presenter: it emits the command chosen (`run`) and closes.
const props = defineProps<{ commands: readonly BoundCommand[] }>();
const open = defineModel<boolean>("open", { required: true });
const emit = defineEmits<{ run: [id: string] }>();
const groups = computed(() => paletteGroups(props.commands));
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
  <UModal v-model:open="open" :content="content" title="Commandes" description="Aller à une page, agir sur celle-ci, et les raccourcis de chaque commande.">
    <template #content>
      <UCommandPalette :groups="groups" placeholder="Aller à, faire…" close data-test="palette" @update:model-value="choose" @update:open="open = $event">
        <template #empty>Aucune commande de ce nom.</template>
      </UCommandPalette>
    </template>
  </UModal>
</template>
