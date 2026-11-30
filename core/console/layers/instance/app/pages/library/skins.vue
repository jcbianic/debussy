<script setup lang="ts">
// Orchestrator: the Skins of the Library (ADR 0093, D3 and D12), a shelf of the page Library that this layer declares (`library` in its meta: the
// Library's selector offers it, counting the palettes and the styles the sources offer, naming no brick). Two kinds side by side, each its list and
// its screen of trust: a palette (colours) or a style (a base and typed values) offered is seen first (written nowhere), then pulled at the version
// shown; a pulled one is chosen in the appearance. Read when shown, never polled: useInstancePalettes and useInstanceStyles alone read and act.
import type { PaletteOffer } from "../../utils/palettes";
import type { StyleOffer } from "../../utils/styles";

definePageMeta({
  crumbs: [{ label: tk("instance.skins.parent"), to: "/library/skills" }, { label: tk("instance.skins.kind") }],
  library: { label: tk("instance.skins.kind"), order: 110, kinds: { palette: tk("instance.palettes.count"), style: tk("instance.styles.count") } },
});
const { t } = useI18n();
const bar = useLibraryBar();

/** One kind of the shelf: its offers, the one on its screen of trust, and the acts that open it and pull it. */
function shelf<O extends { word: string; source: string; version: string }>(lib: ReturnType<typeof useInstanceCopied<O>>) {
  const screen = shallowRef<O | null>(null);
  const screening = ref(false);
  const see = async (word: string, source: string) => { const shown = await lib.preview(word, source); if (shown) { screen.value = shown; screening.value = true; } };
  const pull = async () => { if (screen.value && await lib.pull(screen.value.word, screen.value.source, screen.value.version)) screening.value = false; };
  return { lib, screen, screening, see, pull };
}
const palettes = shelf<PaletteOffer>(useInstancePalettes(bar.changed));
const styles = shelf<StyleOffer>(useInstanceStyles(bar.changed));
const shownPalettes = computed(() => (palettes.lib.offers.value ?? []).filter((o) => paletteMatch(o, bar.filter.value)));
const shownStyles = computed(() => (styles.lib.offers.value ?? []).filter((o) => styleMatch(o, bar.filter.value)));
const nothing = computed(() => !!palettes.lib.offers.value && !!styles.lib.offers.value && bar.filtered.value && !shownPalettes.value.length && !shownStyles.value.length);   // neither kind answers: the bar says where to look
const { screen: paletteScreen, screening: paletteScreening } = palettes;
const { screen: styleScreen, screening: styleScreening } = styles;
useHead({ title: () => t("instance.skins.kind") });
</script>

<template>
  <AppPage keep-tools>
    <template #title>{{ t("instance.skins.parent") }}</template>
    <template #tools><BaseLibraryBar v-bind="bar.props.value" v-on="bar.on" /></template>
    <BaseLibraryEmpty v-if="nothing" v-bind="bar.empty.value" v-on="bar.on" />
    <div v-else class="library-skins">
      <section class="library-skins__kind" aria-labelledby="skins-palettes" data-test="skins-palettes">
        <h2 id="skins-palettes">{{ t("instance.palettes.kind") }}</h2>
        <BaseNotice v-if="palettes.lib.failure.value && !paletteScreening" tone="bad" icon="i-lucide-circle-alert" data-test="library-palettes-error">{{ palettes.lib.failure.value }}</BaseNotice>
        <InstanceLibraryPalettes v-if="palettes.lib.offers.value" :offers="shownPalettes" :busy="palettes.lib.busy.value" @open="palettes.see" @source="bar.setSource" />
        <BaseEmpty v-else>{{ t("instance.palettes.reading") }}</BaseEmpty>
      </section>
      <section class="library-skins__kind" aria-labelledby="skins-styles" data-test="skins-styles">
        <h2 id="skins-styles">{{ t("instance.styles.kind") }}</h2>
        <BaseNotice v-if="styles.lib.failure.value && !styleScreening" tone="bad" icon="i-lucide-circle-alert" data-test="library-styles-error">{{ styles.lib.failure.value }}</BaseNotice>
        <InstanceLibraryStyles v-if="styles.lib.offers.value" :offers="shownStyles" :busy="styles.lib.busy.value" @open="styles.see" @source="bar.setSource" />
        <BaseEmpty v-else>{{ t("instance.styles.reading") }}</BaseEmpty>
      </section>
    </div>
    <InstancePaletteScreen v-model:open="paletteScreening" :screen="paletteScreen" :busy="palettes.lib.busy.value" :error="paletteScreening ? palettes.lib.failure.value : ''" @pull="palettes.pull" />
    <InstanceStyleScreen v-model:open="styleScreening" :screen="styleScreen" :busy="styles.lib.busy.value" :error="styleScreening ? styles.lib.failure.value : ''" @pull="styles.pull" />
  </AppPage>
</template>
