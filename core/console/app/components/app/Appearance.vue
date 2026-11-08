<script setup lang="ts">
// L'apparence de la console, au pied de la barre latérale : le skin et le mode (Auto, Clair, Sombre), dans un panneau qu'ouvre un bouton.
// Les listes et les valeurs viennent du layout (useSkin, useMode) ; la barre repliée, le bouton n'est plus qu'une icône.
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
