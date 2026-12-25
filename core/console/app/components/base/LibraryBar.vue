<script setup lang="ts">
const props = defineProps<{ tabs: readonly { to: string; label: string; apart?: boolean }[]; counts?: Readonly<Record<string, number | string | null>>; sources?: readonly { source: string; n: number | null }[]; source?: string; term?: string; found?: number | null; failure?: string }>();
const emit = defineEmits<{ source: [source: string]; term: [term: string]; enter: [] }>();
const { t } = useI18n();
const chosen = computed({ get: () => props.source ?? "", set: (source: string) => emit("source", source) });
</script>

<template>
  <div class="library-bar">
    <BaseTabs :tabs="tabs" :counts="counts" :label="t('shell.library.views')" />
    <div v-if="sources" class="library-bar__find" role="search" :aria-label="t('shell.library.find')">
      <label class="library-source" :data-on="source || undefined">
        <UIcon name="i-lucide-library" class="library-source__icon icon-s" />
        <span class="library-source__face">{{ source || t("shell.library.allSources") }}</span>
        <UIcon name="i-lucide-chevrons-up-down" class="library-source__icon icon-s" />
        <select v-model="chosen" class="library-source__select" :aria-label="t('shell.library.source')" data-test="library-source-select">
          <option value="">{{ t("shell.library.allSources") }}</option>
          <option v-for="o in sources" :key="o.source" :value="o.source">{{ o.n === null ? o.source : t("shell.library.sourceOption", { source: o.source, n: o.n }) }}</option>
        </select>
      </label>
      <div class="library-search">
        <BaseSearch :model-value="term ?? ''" :label="t('shell.library.search')" :placeholder="t('shell.library.search')" data-test="library-search" @update:model-value="(q: string) => $emit('term', q)"
                    @keydown.esc="$emit('term', '')" @keydown.enter.prevent="$emit('enter')" />
        <button v-if="term" type="button" class="library-search__clear" :aria-label="t('shell.library.clear')" data-test="library-search-clear" @click="$emit('term', '')"><UIcon name="i-lucide-x" class="icon-s" /></button>
      </div>
      <p class="sr-only" aria-live="polite" data-test="library-live">{{ term?.trim() && found !== null ? (found ? t("shell.library.found", { n: found }, found) : t("shell.library.nothing")) : "" }}</p>
    </div>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="library-refused">{{ failure }}</BaseNotice>
  </div>
</template>
