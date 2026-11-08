<script setup lang="ts">
// Un diff, ligne à ligne : l'ajout, le retrait, l'en-tête de bloc et le contexte ont chacun leur teinte (data-kind).
defineProps<{ lines: readonly string[] }>();
</script>

<template>
  <pre class="diff mono"><span v-for="(l, i) in lines" :key="i" :data-kind="diffKind(l)">{{ l || " " }}
</span></pre>
</template>
