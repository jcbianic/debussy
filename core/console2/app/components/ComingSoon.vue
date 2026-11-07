<script setup lang="ts">
// Une fonctionnalité que le cœur ne produit pas encore : on le dit, on ne la simule pas.
defineProps<{ title: string; text?: string }>();
</script>

<template>
  <section class="soon" aria-labelledby="soon-t">
    <UIcon name="i-lucide-hourglass" class="size-6" />
    <h1 id="soon-t">{{ title }}</h1>
    <p>{{ text ?? "Debussy ne produit pas encore cette information. Elle apparaîtra ici dès que le cœur la fournira." }}</p>
    <span class="tag">À venir</span>
  </section>
</template>

<style scoped>
.soon { display: flex; flex-direction: column; align-items: flex-start; gap: 10px; margin: 28px; padding: 24px; max-width: 560px; border: 1px dashed var(--sk-line2); border-radius: var(--sk-radius); color: var(--sk-ink2); }
h1 { margin: 0; font: var(--sk-title-weight) 22px/1.2 var(--sk-font-display); color: var(--sk-ink); }
p { margin: 0; font-size: 14px; line-height: 1.5; max-width: 52ch; }
.tag { padding: 1px 10px; border-radius: 99px; background: var(--sk-sunk); font: 600 11px/20px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--sk-ink2); }
</style>
