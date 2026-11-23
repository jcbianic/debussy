<script setup lang="ts">
// The screen of trust of a palette (ADR 0092, D3): what pulling it would write, read and written nowhere. A palette is data, the colours of both modes
// (each already checked as a colour by the brick); no CSS, no style is pulled. Presenter: the page pulls (it holds the word, the source and the version).
import type { PaletteOffer } from "../../utils/palettes";

defineProps<{ screen: PaletteOffer | null; busy?: boolean; error?: string }>();
const open = defineModel<boolean>("open", { default: false });
defineEmits<{ pull: [] }>();
const { t } = useI18n();
</script>

<template>
  <BaseFormDialog v-if="screen" v-model:open="open" :title="t('instance.palettes.screenTitle', { word: screen.word })" :submit="t('instance.palettes.pull')" :busy="busy" :error="error" @submit="$emit('pull')">
    <div class="template-screen" data-test="palette-screen">
      <p class="agent-title">{{ t("instance.palettes.from", { word: screen.word, source: screen.source, version: screen.version }) }}</p>
      <dl class="template-screen__grants">
        <dt>{{ t("instance.palettes.name") }}</dt><dd>{{ screen.name || screen.word }}</dd>
        <dt data-test="palette-screen-mode">{{ t("instance.palettes.light") }}</dt>
        <dd class="mono">{{ paletteColours(screen, "light") }}</dd>
        <dt data-test="palette-screen-mode">{{ t("instance.palettes.dark") }}</dt>
        <dd class="mono">{{ paletteColours(screen, "dark") }}</dd>
      </dl>
      <p data-test="palette-screen-data">{{ t("instance.palettes.dataOnly") }}</p>
    </div>
  </BaseFormDialog>
</template>
