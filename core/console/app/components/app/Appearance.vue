<script setup lang="ts">
// The console's appearance, at the foot of the sidebar: the palette, the style, the mode (Auto, Clair, Sombre) and the language, in a panel
// opened by a button. The waiting screen (Animated, Still, Bare; the sentence on reduced motion when `reduced`; the lake, populated or empty, one toggle). The lists and the values come from the layout (useAppearance, useMode); with the sidebar folded, the button is only an icon.
defineProps<{ palettes: readonly { id: PaletteId; label: string; hint?: string }[]; styles: readonly { id: StyleId; label: string; hint?: string }[]; modes: readonly { id: ModeId; label: string; hint?: string }[]; languages: readonly { id: Language; label: string }[]; curtains: readonly { id: CurtainId; label: string }[]; lake: LakeId; collapsed: boolean; reduced?: boolean }>();
const palette = defineModel<PaletteId>("palette", { required: true });
const style = defineModel<StyleId>("style", { required: true });
const mode = defineModel<ModeId>("mode", { required: true });
const curtain = defineModel<CurtainId>("curtain", { required: true });
const language = defineModel<Language>("language", { required: true });
defineEmits<{ open: []; lake: [] }>();
</script>

<template>
  <UPopover :content="{ side: 'top', align: 'start' }" @update:open="(o: boolean) => o && $emit('open')">
    <button type="button" class="rail__link" :aria-label="$t('shell.appearance.title')" data-test="appearance">
      <UIcon name="i-lucide-palette" class="icon-l" />
      <span v-if="!collapsed" class="rail__text"><b>{{ $t('shell.appearance.title') }}</b></span>
    </button>
    <template #content>
      <div class="appearance">
        <span class="appearance__label">{{ $t('shell.appearance.palette') }}</span>
        <BaseSegmented v-model="palette" :options="palettes" :label="$t('shell.appearance.palette')" data-test="appearance-palette" />
        <span class="appearance__label">{{ $t('shell.appearance.style') }}</span>
        <BaseSegmented v-model="style" :options="styles" :label="$t('shell.appearance.style')" data-test="appearance-style" />
        <span class="appearance__label">{{ $t('shell.appearance.mode') }}</span>
        <BaseSegmented v-model="mode" :options="modes" :label="$t('shell.appearance.mode')" data-test="appearance-mode" />
        <span class="appearance__label">{{ $t('shell.appearance.curtain.title') }}</span>
        <BaseSegmented v-model="curtain" :options="curtains" :label="$t('shell.appearance.curtain.title')" data-test="appearance-curtain" />
        <UButton size="xs" color="neutral" variant="outline" :icon="lake === 'populated' ? 'i-lucide-bird' : 'i-lucide-waves'" :label="lake === 'populated' ? $t('shell.appearance.lake.populated') : $t('shell.appearance.lake.empty')" :aria-pressed="lake === 'populated'" data-test="appearance-lake" @click="$emit('lake')" />
        <p v-if="reduced" class="appearance__label" data-test="appearance-reduced">{{ $t('shell.appearance.curtain.reduced') }}</p>
        <span class="appearance__label">{{ $t('shell.appearance.language') }}</span>
        <BaseSegmented v-model="language" :options="languages" :label="$t('shell.appearance.language')" data-test="appearance-language" />
      </div>
    </template>
  </UPopover>
</template>
