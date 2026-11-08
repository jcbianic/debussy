<script setup lang="ts">
// Le fil d'Ariane : la page Sessions, puis la session ouverte. Rien d'autre : l'en-tête n'affiche que ce que la console sait faire.
const route = useRoute();
const nav = useNav();
const crumbs = computed(() => {
  const [a, b] = route.path.split("/").filter(Boolean);
  const out: { label: string; to?: string }[] = [{ label: "Sessions", to: "/" }];
  if (a === "sessions" && b) out.push({ label: decodeURIComponent(b) });
  return out;
});
</script>

<template>
  <header class="topbar">
    <button v-if="nav.narrow.value" id="nav-menu" type="button" class="topbar__menu" aria-label="Ouvrir la navigation" aria-controls="rail" :aria-expanded="nav.open.value" @click="nav.open.value = true"><UIcon name="i-lucide-menu" class="icon-xl" /></button>
    <nav aria-label="Fil d'Ariane" class="crumbs">
      <template v-for="(c, i) in crumbs" :key="i">
        <UIcon v-if="i" name="i-lucide-chevron-right" class="icon-s crumbs__sep" />
        <span v-if="i === crumbs.length - 1" aria-current="page" class="crumbs__cur">{{ c.label }}</span>
        <NuxtLink v-else :to="c.to!">{{ c.label }}</NuxtLink>
      </template>
    </nav>
    <div class="topbar__tools"><AppThemePicker /><ClientOnly><UColorModeButton /></ClientOnly></div>
  </header>
</template>
