<script setup lang="ts">
// The instance's catalogue of styles (ADR 0093, D12): each style a source offers, with its base, its state and its source. A source that moved since
// is a pill, nothing to choose; a pulled file that no longer reads says why. One offered is seen first, on the screen of trust, then pulled:
// « Voir et tirer » only asks the page to open it. A pulled style is chosen in the console's appearance. Presenter: the page acts (useInstanceStyles).
import type { StyleOffer } from "../../utils/styles";

const props = defineProps<{ offers: StyleOffer[]; busy?: boolean }>();
defineEmits<{ open: [word: string, source: string]; source: [source: string] }>();
const { t } = useI18n();
const shown = computed(() => stylesOrdered(props.offers));
</script>

<template>
  <section class="skins-section" data-test="library-styles">
    <ul v-if="shown.length" class="skins-shelf" role="list">
      <li v-for="s in shown" :key="`${s.source}/${s.word}`" class="skin" data-test="library-style">
        <div class="skin__sample" aria-hidden="true">
          <div class="skin__panel" data-test="library-style-sample" :style="styleSample(s)">{{ t("instance.styles.panel") }} <b>{{ t("instance.styles.button") }}</b></div>
        </div>
        <div class="skin__body">
          <div class="skin__main">
            <b class="mono">{{ styleTitle(s) }}</b>
            <span class="skin__meta">
              <BasePill :tone="s.state === 'pulled' ? 'ok' : 'neutral'">{{ s.state === "pulled" ? t("instance.styles.pulled") : t("instance.styles.offered") }}</BasePill>
              <BasePill v-if="s.update" tone="warn" outline data-test="library-style-update">{{ t("instance.styles.moved") }}</BasePill>
              <span v-if="s.base">{{ t("instance.styles.on", { base: s.base }) }}</span>
              <BaseLibraryBy v-if="s.source" :source="s.source" @source="$emit('source', $event)" />
            </span>
            <span v-if="s.problem" class="skin__meta" data-test="library-style-problem">{{ s.problem }}</span>
          </div>
          <UButton v-if="s.state === 'to_pull'" size="xs" icon="i-lucide-shield-check" :label="t('instance.styles.open')" :disabled="busy" data-test="library-style-open" @click="$emit('open', s.word, s.source)" />
        </div>
      </li>
    </ul>
    <BaseEmpty v-else>{{ t("instance.styles.none") }}</BaseEmpty>
  </section>
</template>
