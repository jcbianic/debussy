<script setup lang="ts">
// The column of the changed files, one row each, stacked: its name, its folder, its lines added and removed. The open one is lit;
// a click chooses another (`select`, with the file's key).
import type { CardChange } from "../../utils/cards";

defineProps<{ files: readonly CardChange[]; selected: CardChange | null }>();
const emit = defineEmits<{ select: [key: string] }>();
</script>

<template>
  <ul class="card-files" role="list" data-test="card-files">
    <li v-for="c in files" :key="cardChangeKey(c)">
      <button type="button" class="card-changed" :aria-current="c === selected || undefined" data-test="card-change" @click="emit('select', cardChangeKey(c))">
        <span class="card-changed__name"><b>{{ cardFileName(c.path).name }}</b><small class="mono">{{ cardFileName(c.path).dir }}</small></span>
        <span class="card-changed__n num"><i class="card-add">+{{ c.added }}</i> <i class="card-del">−{{ c.removed }}</i></span>
      </button>
    </li>
  </ul>
</template>
