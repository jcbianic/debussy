<script setup lang="ts">
// The diff of the open file, alone: its path and its lines added and removed above, then its lines, tinted.
import type { CardChange } from "../../utils/cards";

defineProps<{ file: CardChange }>();
</script>

<template>
  <section class="card-diff" data-test="card-diff">
    <header class="card-diff__head">
      <b class="mono">{{ file.path }}</b>
      <span class="num"><i class="card-add">+{{ file.added }}</i> <i class="card-del">−{{ file.removed }}</i></span>
    </header>
    <BaseDiff :lines="file.diff" />
  </section>
</template>
