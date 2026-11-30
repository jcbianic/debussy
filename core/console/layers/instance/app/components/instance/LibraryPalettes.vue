<script setup lang="ts">
// The instance's catalogue of palettes (ADR 0093, D3): each palette a source offers, with its state and its source. A source that moved since is a
// pill, nothing to choose; a pulled file that no longer reads says why. One offered is seen first, on the screen of trust, then pulled: « Voir et
// tirer » only asks the page to open it. A pulled palette is chosen in the console's appearance. Presenter: the page acts (useInstancePalettes).
import type { PaletteOffer } from "../../utils/palettes";

const props = defineProps<{ offers: PaletteOffer[]; busy?: boolean }>();
defineEmits<{ open: [word: string, source: string]; source: [source: string] }>();
const { t } = useI18n();
const shown = computed(() => palettesOrdered(props.offers));
const MODES = ["light", "dark"] as const;
/** The colours of a mode as custom properties (`--sk-swatch-ground`…), bound here and drawn by the stylesheet alone. */
const swatchStyle = (p: PaletteOffer, mode: (typeof MODES)[number]) => Object.fromEntries(paletteSwatch(p, mode).map(([k, c]) => [`--sk-swatch-${k}`, c]));
</script>

<template>
  <section class="skins-section" data-test="library-palettes">
    <ul v-if="shown.length" class="skins-shelf" role="list">
      <li v-for="p in shown" :key="`${p.source}/${p.word}`" class="skin" data-test="library-palette">
        <div class="skin__swatch">
          <div v-for="mode in MODES" :key="mode" class="skin__mode" :data-mode="mode" :aria-label="mode === 'light' ? t('instance.palettes.light') : t('instance.palettes.dark')" role="img" data-test="library-palette-mode" :style="swatchStyle(p, mode)">
            <i v-for="[token] in paletteSwatch(p, mode)" :key="token" :data-token="token" />
          </div>
        </div>
        <div class="skin__body">
          <div class="skin__main">
            <b class="mono">{{ paletteTitle(p) }}</b>
            <span class="skin__meta">
              <BasePill :tone="p.state === 'pulled' ? 'ok' : 'neutral'">{{ p.state === "pulled" ? t("instance.palettes.pulled") : t("instance.palettes.offered") }}</BasePill>
              <BasePill v-if="p.update" tone="warn" outline data-test="library-palette-update">{{ t("instance.palettes.moved") }}</BasePill>
              <BaseLibraryBy v-if="p.source" :source="p.source" @source="$emit('source', $event)" />
            </span>
            <span v-if="p.problem" class="skin__meta" data-test="library-palette-problem">{{ p.problem }}</span>
          </div>
          <UButton v-if="p.state === 'to_pull'" size="xs" icon="i-lucide-shield-check" :label="t('instance.palettes.open')" :disabled="busy" data-test="library-palette-open" @click="$emit('open', p.word, p.source)" />
        </div>
      </li>
    </ul>
    <BaseEmpty v-else>{{ t("instance.palettes.none") }}</BaseEmpty>
  </section>
</template>
