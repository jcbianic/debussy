<script setup lang="ts">
// The console's appearance, at the foot of the sidebar: the palette, the style and the mode (Auto, Clair, Sombre), in a panel
// opened by a button. The lists and the values come from the layout (useAppearance, useMode); with the sidebar folded, the button is only an icon.
defineProps<{ palettes: readonly { id: PaletteId; label: string; hint?: string }[]; styles: readonly { id: StyleId; label: string; hint?: string }[]; modes: readonly { id: ModeId; label: string; hint?: string }[]; collapsed: boolean }>();
const palette = defineModel<PaletteId>("palette", { required: true });
const style = defineModel<StyleId>("style", { required: true });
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
        <span class="appearance__label">Palette</span>
        <BaseSegmented v-model="palette" :options="palettes" label="Palette" data-test="appearance-palette" />
        <span class="appearance__label">Style</span>
        <BaseSegmented v-model="style" :options="styles" label="Style" data-test="appearance-style" />
        <span class="appearance__label">Mode</span>
        <BaseSegmented v-model="mode" :options="modes" label="Mode" data-test="appearance-mode" />
      </div>
    </template>
  </UPopover>
</template>
