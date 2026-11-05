<script setup lang="ts">
// Le bandeau « supervision en panne » (SUP-12) : un superviseur a raté 2 réveils de suite. Il relit /api/supervision toutes les 30 s (la vue
// est partagée : la page Supervision lit la même) ; sans cœur, ou personne en panne, rien. `link` : mène au panneau Supervision.
// `poll: false` : la page qui le montre relit déjà la vue (le board, SUP-16), il ne la relit pas une seconde fois.
const props = defineProps<{ link?: boolean; poll?: boolean }>();
const { view } = useSupervision({ poll: props.poll !== false });
const banner = computed(() => downBanner(view.value));
</script>

<template>
  <p v-if="banner" class="down" role="status" data-testid="supervision-down">
    <UIcon name="i-lucide-shield-alert" class="size-4" />
    <span>{{ banner.text }}</span>
    <NuxtLink v-if="link" class="lnk" to="/control/supervision">Voir la supervision</NuxtLink>
  </p>
</template>

<style scoped>
.down { display: flex; align-items: center; flex-wrap: wrap; gap: 6px 8px; margin: 0; padding: 8px 12px; border-radius: var(--sk-radius); background: color-mix(in oklab, var(--sk-bad) 14%, transparent); color: var(--sk-ink); font-size: 13px; }
.down > :first-child { flex: none; color: var(--sk-bad); }
.down span { flex: 1 1 260px; min-width: 0; }
.lnk { color: var(--sk-accent); font: 600 12.5px var(--sk-font-ui); text-decoration: none; white-space: nowrap; }
</style>
