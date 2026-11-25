<script setup lang="ts">
// The screen of trust of a style (ADR 0093, D12): what pulling it would write, read and written nowhere. A style is data, a base of the console and
// typed values (each already checked by the brick, then again by the console before it dresses <html>); no CSS is pulled. Presenter: the page pulls
// (it holds the word, the source and the version).
import type { StyleOffer } from "../../utils/styles";

defineProps<{ screen: StyleOffer | null; busy?: boolean; error?: string }>();
const open = defineModel<boolean>("open", { default: false });
defineEmits<{ pull: [] }>();
const { t } = useI18n();
</script>

<template>
  <BaseFormDialog v-if="screen" v-model:open="open" :title="t('instance.styles.screenTitle', { word: screen.word })" :submit="t('instance.styles.pull')" :busy="busy" :error="error" @submit="$emit('pull')">
    <div class="template-screen" data-test="style-screen">
      <p class="agent-title">{{ t("instance.styles.from", { word: screen.word, source: screen.source, version: screen.version }) }}</p>
      <dl class="template-screen__grants">
        <dt>{{ t("instance.styles.name") }}</dt><dd>{{ screen.name || screen.word }}</dd>
        <template v-for="[key, value] in styleSettings(screen)" :key="key">
          <dt class="mono" data-test="style-screen-setting">{{ key }}</dt><dd class="mono">{{ value }}</dd>
        </template>
      </dl>
      <p data-test="style-screen-data">{{ t("instance.styles.dataOnly") }}</p>
    </div>
  </BaseFormDialog>
</template>
