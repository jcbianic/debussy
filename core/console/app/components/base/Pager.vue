<script setup lang="ts">
// A list's pagination: « 11–20 sur 87 », previous, the numbers (the first, the last, the current one and its neighbours), next, and the
// choice of how many per page. It reads nothing: it emits the page or the size asked for.
const props = defineProps<{ page: number; pages: number; from: number; to: number; total: number; size: number; sizes: readonly number[] }>();
defineEmits<{ page: [page: number]; size: [size: number] }>();
const numbers = computed(() => pageWindow(props.page, props.pages));
</script>

<template>
  <nav class="pager" :aria-label="$t('shell.pager.navigation')">
    <span class="pager__range num" data-test="range">{{ $t('shell.pager.range', { from, to, total }) }}</span>
    <div class="pager__nav">
      <button type="button" :disabled="page <= 1" :aria-label="$t('shell.pager.previous')" @click="$emit('page', page - 1)"><UIcon name="i-lucide-chevron-left" class="icon-m" /></button>
      <template v-for="(n, i) in numbers" :key="i">
        <span v-if="n === '…'" class="pager__gap">…</span>
        <button v-else type="button" :aria-current="n === page ? 'page' : undefined" :aria-label="$t('shell.pager.page', { n })" @click="$emit('page', n)">{{ n }}</button>
      </template>
      <button type="button" :disabled="page >= pages" :aria-label="$t('shell.pager.next')" @click="$emit('page', page + 1)"><UIcon name="i-lucide-chevron-right" class="icon-m" /></button>
    </div>
    <label class="pager__size">{{ $t('shell.pager.size') }}
      <select :value="size" @change="$emit('size', Number(($event.target as HTMLSelectElement).value))">
        <option v-for="n in sizes" :key="n" :value="n">{{ n }}</option>
      </select>
    </label>
  </nav>
</template>
