<script setup lang="ts">
// La preuve d'un constat : une maquette de l'écran, ou le journal du test. Une vraie capture viendra du cœur (proofs).
import type { Finding } from "~/utils/releases";
defineProps<{ proof: NonNullable<Finding["proof"]> }>();
const R = L.releases.review;
</script>
<template>
  <figure class="r-proof">
    <div v-if="proof.kind === 'counter'" class="r-mock"><div class="h">{{ R.counter.head }}</div><div class="row"><span>{{ R.counter.row }}</span><b class="bad r-mono">112 %</b></div><div class="mb"><i style="width: 100%; background: var(--sk-bad)" /></div><div class="r-cap">{{ R.counter.note }}</div></div>
    <div v-else-if="proof.kind === 'dup'" class="r-mock"><div class="cols"><div v-for="(f, k) in ['card/PinButton.vue', 'margin/MarginPin.vue']" :key="f"><b>{{ f }}</b><div class="lines"><i v-for="(w, j) in (k ? [88, 70, 92, 40, 80, 74] : [88, 70, 92, 60, 80, 74])" :key="j" :style="{ width: w + '%' }" /></div></div></div></div>
    <div v-else-if="proof.kind === 'label'" class="r-mock"><div class="cols"><div><span class="r-cap">{{ R.card }}</span><div class="btn">{{ R.remove }}</div></div><div><span class="r-cap">{{ R.margin }}</span><div class="btn">{{ R.unpin }}</div></div></div></div>
    <pre v-else class="r-log">✓ affiche les épingles (3)
  ordre reçu : [a, c, b]   → test vert
  ordre attendu : [a, b, c] → non vérifié</pre>
    <figcaption class="r-cap">{{ proof.caption }}</figcaption>
  </figure>
</template>
