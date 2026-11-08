<script setup lang="ts">
// La pagination d'une liste : « 11–20 sur 87 », précédent, les numéros (la première, la dernière, la courante et ses voisines), suivant,
// et le choix du nombre par page. Elle ne lit rien : elle émet la page ou la taille demandée.
const props = defineProps<{ page: number; pages: number; from: number; to: number; total: number; size: number; sizes: readonly number[] }>();
defineEmits<{ page: [page: number]; size: [size: number] }>();
const numbers = computed(() => pageWindow(props.page, props.pages));
</script>

<template>
  <nav class="pager" aria-label="Pagination">
    <span class="pager__range num" data-test="range">{{ from }}–{{ to }} sur {{ total }}</span>
    <div class="pager__nav">
      <button type="button" :disabled="page <= 1" aria-label="Page précédente" @click="$emit('page', page - 1)"><UIcon name="i-lucide-chevron-left" class="icon-m" /></button>
      <template v-for="(n, i) in numbers" :key="i">
        <span v-if="n === '…'" class="pager__gap">…</span>
        <button v-else type="button" :aria-current="n === page ? 'page' : undefined" :aria-label="`Page ${n}`" @click="$emit('page', n)">{{ n }}</button>
      </template>
      <button type="button" :disabled="page >= pages" aria-label="Page suivante" @click="$emit('page', page + 1)"><UIcon name="i-lucide-chevron-right" class="icon-m" /></button>
    </div>
    <label class="pager__size">Par page
      <select :value="size" @change="$emit('size', Number(($event.target as HTMLSelectElement).value))">
        <option v-for="n in sizes" :key="n" :value="n">{{ n }}</option>
      </select>
    </label>
  </nav>
</template>
