<script setup lang="ts">
import type { HomeSession } from "~/utils/home";

// L'état calme : rien n'attend l'humain dans ce contexte. On dit ce qui tourne et la dernière livraison, jamais un zéro.
defineProps<{ sessions: HomeSession[]; last?: { task: string; title: string; deliveryMin?: number; agoMin: number } }>();
</script>

<template>
  <article class="hero" aria-labelledby="home-calm-t">
    <div class="pave"><UIcon name="i-lucide-check" class="size-7" aria-hidden="true" /></div>
    <div class="hbody">
      <h2 id="home-calm-t" class="htitle">Rien ne t'attend</h2>
      <template v-if="sessions.length">
        <p class="eyebrow">{{ sessions.length }} {{ sessions.length > 1 ? "sessions en cours" : "session en cours" }}</p>
        <HomeSessions :items="sessions" />
      </template>
      <p v-if="last" class="lastd">Dernière livraison : <span class="mono">{{ last.task }}</span> « {{ last.title }} »<template v-if="last.deliveryMin !== undefined">, livrée en {{ dur(last.deliveryMin) }}</template>, {{ ago(last.agoMin) }}.</p>
    </div>
  </article>
</template>

<style scoped>
.hero { display: grid; grid-template-columns: auto minmax(0, 1fr); align-items: stretch; gap: 16px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); overflow: hidden; }
.pave { display: flex; align-items: center; justify-content: center; min-width: 76px; padding: 14px 18px; background: var(--sk-sunk); color: var(--sk-ink2); }
html[data-skin="partition"] .pave { margin: 10px 0 10px 10px; border-radius: calc(var(--sk-radius) - 3px); }
.hbody { display: flex; flex-direction: column; justify-content: center; gap: 8px; padding: 14px 16px 14px 0; min-width: 0; }
.hbody p, .htitle { margin: 0; }
.htitle { font: var(--sk-title-weight) 22px/1.2 var(--sk-font-display); letter-spacing: var(--sk-title-tracking); }
.eyebrow { font: 600 11px var(--sk-font-mono); letter-spacing: .1em; text-transform: uppercase; color: var(--sk-ink2); }
.lastd { font-size: 13px; color: var(--sk-ink2); }
.lastd .mono { color: var(--sk-ink); font-weight: 600; }
@media (max-width: 640px) {
  .hero { grid-template-columns: minmax(0, 1fr); gap: 0; }
  .pave { justify-content: flex-start; margin: 0 !important; border-radius: 0 !important; padding: 10px 14px; }
  .hbody { padding: 12px 14px 14px; }
}
</style>
