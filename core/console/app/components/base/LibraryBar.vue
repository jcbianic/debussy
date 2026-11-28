<script setup lang="ts">
// The bar of the Library, the same on each of its views: a link per view (the shell reads them from the router, `useLibraryBar`), the tabs,
// and, beneath, apart from them, the band to find (`find` slot: the source and the search, filled by a later slice; none drawn while it is empty).
// Presenter: props in (`counts`, by tab label: what each view holds, a dash while it is not read), the router stays with the page.
defineProps<{ tabs: readonly { to: string; label: string; apart?: boolean }[]; counts?: Readonly<Record<string, number | null>> }>();
const { t } = useI18n();
</script>

<template>
  <div class="library-bar">
    <BaseTabs :tabs="tabs" :counts="counts" :label="t('shell.library.views')" />
    <div v-if="$slots.find" class="library-bar__find"><slot name="find" /></div>
  </div>
</template>
