<script setup lang="ts">
// L'onglet Prototype (groupe Cadrage) : les écrans déposés avant le Go (bridge/review/improve-<id>-proto-<écran>.png, `card-proto`),
// un par écran, sa légende au-dessus (lue d'un coup d'œil, l'image fait 844 px de haut), en grand à 390 px. ← / → passent d'un écran à l'autre dans la visionneuse (ProofImage).
import type { ProtoScreen } from "~/composables/card-detail/load";

// `intro` : le chapeau ; absent, celui du Prototype (avant le Go). La Conception, qui vient après le Go, donne le sien.
const props = defineProps<{ screens: ProtoScreen[]; intro?: string }>();
const gallery = computed(() => props.screens.map((s) => ({ src: s.src, alt: L.card.proto.alt(s.name) })));
</script>

<template>
  <div class="pane">
    <p class="intro">{{ intro ?? L.card.proto.intro }}</p>
    <ul class="screens">
      <li v-for="s in screens" :key="s.id">
        <figure>
          <figcaption><strong>{{ s.name }}</strong><span v-if="s.caption">{{ s.caption }}</span></figcaption>
          <CardProofImage :src="s.src" :alt="L.card.proto.alt(s.name)" :ratio="390 / 844" :gallery="gallery" />
        </figure>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.pane { display: flex; flex-direction: column; gap: 16px; }
.intro { margin: 0; font-size: 13.5px; color: var(--sk-ink2); }
.screens { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 24px; }
.screens li { width: 390px; max-width: 100%; }
figure { margin: 0; display: flex; flex-direction: column; gap: 8px; }
figcaption { min-height: 3.9em; display: flex; flex-direction: column; gap: 2px; font-size: 13px; line-height: 1.45; color: var(--sk-ink2); }
figcaption strong { color: var(--sk-ink); font-weight: 600; }
</style>
