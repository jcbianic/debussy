<script setup lang="ts">
// PROTOTYPE : le nom d'une session dans un arbre : les traits de ses ancêtres, le chevron qui déplie ses enfants, son nom (lien), leur nombre.
import type { Row } from "../../../utils/sessions-prototype";

defineProps<{ row: Row; selected?: boolean }>();
const emit = defineEmits<{ toggle: [id: string] }>();
</script>

<template>
  <span class="tree-name" :data-context="row.context || undefined">
    <span v-for="(g, i) in row.guides" :key="i" class="tree-name__guide" :data-line="g || undefined" />
    <span v-if="row.depth" class="tree-name__elbow" :data-last="row.last || undefined" />
    <button v-if="row.children.length" type="button" class="tree-name__fold" :aria-expanded="row.open" :aria-label="row.open ? 'Replier' : 'Déplier'"
            @click.stop="emit('toggle', row.s.id)">
      <UIcon :name="row.open ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" />
    </button>
    <span v-else class="tree-name__leaf" />
    <span class="tree-name__text">
      <NuxtLink :to="`/sessions/${encodeURIComponent(row.s.name)}`" class="sess-link" @click.stop>{{ row.depth && row.s.name.startsWith(`${row.s.owner}.`) ? row.s.name.slice(row.s.owner.length) : row.s.name }}</NuxtLink>
      <small v-if="row.s.closed" class="sess-tag">fermée · {{ row.s.closed_reason }}</small>
    </span>
    <span v-if="row.descendants" class="tree-name__count" :title="`${row.descendants} session(s) en dessous${row.liveBelow ? `, dont ${row.liveBelow} en cours` : ''}`">
      <UIcon name="i-lucide-git-fork" />{{ row.descendants }}<b v-if="row.liveBelow">·{{ row.liveBelow }}</b>
    </span>
  </span>
</template>
