<script setup lang="ts">
// The console's appearance, at the foot of the sidebar: the skin and the mode (Auto, Clair, Sombre), in a panel opened by a button. The
// lists and the values come from the layout (useSkin, useMode); with the sidebar folded, the button is only an icon.
defineProps<{ skins: readonly { id: SkinId; label: string; hint?: string }[]; modes: readonly { id: ModeId; label: string; hint?: string }[]; collapsed: boolean }>();
const skin = defineModel<SkinId>("skin", { required: true });
const mode = defineModel<ModeId>("mode", { required: true });
</script>

<template>
  <UPopover :content="{ side: 'top', align: 'start' }">
    <button type="button" class="rail__link" aria-label="Apparence" data-test="appearance">
      <UIcon name="i-lucide-palette" class="icon-l" />
      <span v-if="!collapsed" class="rail__text"><b>Apparence</b></span>
    </button>
    <template #content>
      <div class="appearance">
        <span class="appearance__label">Skin</span>
        <BaseSegmented v-model="skin" :options="skins" label="Skin" data-test="skin" />
        <span class="appearance__label">Mode</span>
        <BaseSegmented v-model="mode" :options="modes" label="Mode" data-test="mode" />
      </div>
    </template>
  </UPopover>
</template>
