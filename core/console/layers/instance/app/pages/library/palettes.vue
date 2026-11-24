<script setup lang="ts">
// Orchestrator: the palettes the Library offers (ADR 0093, D3), a kind of the page Library that this layer declares (`library` in its meta: the
// Library's selector offers it, counted, naming no brick). A palette offered is seen on its screen of trust (written nowhere), then pulled at the version
// shown; a pulled one is chosen in the appearance. Read when shown, never polled: useInstancePalettes alone reads and acts.
import type { PaletteOffer } from "../../utils/palettes";

definePageMeta({ crumbs: [{ label: tk("instance.palettes.parent"), to: "/library" }, { label: tk("instance.palettes.kind") }], library: { label: tk("instance.palettes.kind"), order: 110, kinds: { palette: tk("instance.palettes.count") } } });
const { t } = useI18n();
const lib = useInstancePalettes();
const screen = ref<PaletteOffer | null>(null);
const screening = ref(false);
const see = async (word: string, source: string) => { const shown = await lib.preview(word, source); if (shown) { screen.value = shown; screening.value = true; } };
const pull = async () => { if (screen.value && await lib.pull(screen.value.word, screen.value.source, screen.value.version)) screening.value = false; };
useHead({ title: () => t("instance.palettes.kind") });
</script>

<template>
  <AppPage>
    <template #title>{{ t("instance.palettes.kind") }}</template>
    <template #actions>
      <UButton to="/library" color="neutral" variant="outline" icon="i-lucide-arrow-left" :label="t('instance.palettes.back')" data-test="library-back" />
    </template>
    <BaseNotice v-if="lib.failure.value && !screening" tone="bad" icon="i-lucide-circle-alert" data-test="library-palettes-error">{{ lib.failure.value }}</BaseNotice>
    <InstanceLibraryPalettes v-if="lib.offers.value" :offers="lib.offers.value" :busy="lib.busy.value" @open="see" />
    <BaseEmpty v-else>{{ t("instance.palettes.reading") }}</BaseEmpty>
    <InstancePaletteScreen v-model:open="screening" :screen="screen" :busy="lib.busy.value" :error="screening ? lib.failure.value : ''" @pull="pull" />
  </AppPage>
</template>
