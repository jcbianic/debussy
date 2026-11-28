<script setup lang="ts">
// The bar of the Library, the same on each of its views: a link per view (the shell reads them from the router, `useLibraryBar`), the tabs,
// and, beneath, apart from them, the band to find: the source to filter the views by (a native selector under a face that says it, which shrinks to its
// icon on a narrow screen while no source is chosen), the search to come. Drawn once the bar is given `sources`.
// Presenter: props in (`counts`, by tab label: what each view holds, a dash while it is not read; `sources`: each with what the shelves hold from it;
// `source`: the one chosen, "" for all), `source` out; the router stays with the page.
defineProps<{ tabs: readonly { to: string; label: string; apart?: boolean }[]; counts?: Readonly<Record<string, number | null>>; sources?: readonly { source: string; n: number }[]; source?: string }>();
defineEmits<{ source: [source: string] }>();
const { t } = useI18n();
</script>

<template>
  <div class="library-bar">
    <BaseTabs :tabs="tabs" :counts="counts" :label="t('shell.library.views')" />
    <div v-if="sources" class="library-bar__find" role="search" :aria-label="t('shell.library.find')">
      <label class="library-source" :data-on="source || undefined">
        <UIcon name="i-lucide-library" class="library-source__icon icon-s" />
        <span class="library-source__face">{{ source || t("shell.library.allSources") }}</span>
        <UIcon name="i-lucide-chevrons-up-down" class="library-source__icon icon-s" />
        <select :value="source ?? ''" class="library-source__select" :aria-label="t('shell.library.source')" data-test="library-source-select" @change="$emit('source', ($event.target as HTMLSelectElement).value)">
          <option value="">{{ t("shell.library.allSources") }}</option>
          <option v-for="o in sources" :key="o.source" :value="o.source">{{ t("shell.library.sourceOption", { source: o.source, n: o.n }) }}</option>
        </select>
      </label>
    </div>
  </div>
</template>
