<script setup lang="ts">
// PROTOTYPE : un pagineur : « 1–15 sur 32 arbres », les numéros, la taille de page.
import type { Page } from "../../../utils/sessions-prototype";

const props = defineProps<{ page: Page<unknown>; unit: string; sessions?: number }>();
const size = defineModel<number>("size", { required: true });
const emit = defineEmits<{ go: [page: number] }>();
const numbers = computed(() => pageNumbers(props.page.page, props.page.pages));
</script>

<template>
  <nav class="pager" aria-label="Pages">
    <span class="pager__range">{{ page.from }}–{{ page.to }} sur {{ page.total }} {{ unit }}<template v-if="sessions"> · {{ sessions }} sessions</template></span>
    <span class="pager__pages">
      <button type="button" :disabled="page.page <= 1" aria-label="Page précédente" @click="emit('go', page.page - 1)"><UIcon name="i-lucide-chevron-left" /></button>
      <template v-for="(n, i) in numbers" :key="i">
        <span v-if="!n" class="pager__gap">…</span>
        <button v-else type="button" :aria-current="n === page.page ? 'page' : undefined" @click="emit('go', n)">{{ n }}</button>
      </template>
      <button type="button" :disabled="page.page >= page.pages" aria-label="Page suivante" @click="emit('go', page.page + 1)"><UIcon name="i-lucide-chevron-right" /></button>
    </span>
    <label class="pager__size">par page
      <select v-model.number="size"><option v-for="n in [10, 15, 25, 50]" :key="n" :value="n">{{ n }}</option></select>
    </label>
  </nav>
</template>
