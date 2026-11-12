<script setup lang="ts">
// The diff of the open file, alone: its path and its lines added and removed above, then its numbered rows, tinted (the numbers on
// each side are the brick's: nothing is counted here). A file cut short says so.
import type { CardChange } from "../../utils/cards";

defineProps<{ file: CardChange }>();
</script>

<template>
  <section class="card-diff" data-test="card-diff">
    <header class="card-diff__head">
      <b class="mono">{{ file.path }}</b>
      <span class="num"><i class="card-add">+{{ file.added }}</i> <i class="card-del">−{{ file.removed }}</i></span>
    </header>
    <pre class="diff diff--rows mono"><span v-for="(r, i) in file.rows" :key="i" :data-kind="r.kind"><i class="diff__n" data-side="old">{{ r.old ?? "" }}</i><i class="diff__n" data-side="new">{{ r.new ?? "" }}</i><code>{{ r.text || " " }}</code>
</span></pre>
    <p v-if="file.truncated" class="card-diff__cut" data-test="card-diff-cut">Diff tronqué : seules les premières lignes sont montrées.</p>
  </section>
</template>
