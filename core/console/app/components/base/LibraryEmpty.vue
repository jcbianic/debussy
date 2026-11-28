<script setup lang="ts">
// What a view of the Library says when the filter leaves it empty: that nothing answers in it, and where something does (a link to each other view that holds
// something, with its figure); or, when nothing does anywhere, how to widen the search: all the sources (with what they hold) and clearing the term.
// Presenter: props in (`view`: its name; `elsewhere`: the other views that answer; `source`, `q`: the filter; `all`: what the view holds from every source),
// `source` and `term` out (the same events as the bar's, `useLibraryBar`).
defineProps<{ view: string; elsewhere: readonly { to: string; label: string; n: number }[]; source?: string; q?: string; all?: number }>();
defineEmits<{ source: [source: string]; term: [term: string] }>();
const { t } = useI18n();
</script>

<template>
  <div class="library-empty" data-test="library-empty">
    <p class="empty" data-test="library-empty-none">{{ t("shell.library.emptyIn", { view }) }}</p>
    <p v-if="elsewhere.length" class="library-empty__where" data-test="library-empty-elsewhere">
      <span>{{ t("shell.library.elsewhere") }}</span>
      <NuxtLink v-for="e in elsewhere" :key="e.to" :to="e.to" class="library-empty__link">{{ e.label }} <b class="mono">{{ e.n }}</b></NuxtLink>
    </p>
    <p v-else-if="(source && all) || q" class="library-empty__where">
      <UButton v-if="source && all" size="xs" color="neutral" variant="outline" :label="t('shell.library.allSourcesN', { n: all })" data-test="library-empty-all" @click="$emit('source', '')" />
      <UButton v-if="q" size="xs" color="neutral" variant="outline" :label="t('shell.library.clear')" data-test="library-empty-clear" @click="$emit('term', '')" />
    </p>
  </div>
</template>
