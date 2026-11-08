<script setup lang="ts">
// Le fil d'Ariane : la page Sessions, puis la session ouverte. Rien d'autre : le header n'affiche que ce que la console sait faire.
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
  <header class="hdr">
    <button v-if="nav.narrow.value" id="nav-menu" type="button" class="menu" aria-label="Ouvrir la navigation" aria-controls="rail" :aria-expanded="nav.open.value" @click="nav.open.value = true"><UIcon name="i-lucide-menu" class="size-5" /></button>
    <nav aria-label="Fil d'Ariane" class="crumbs">
      <template v-for="(c, i) in crumbs" :key="i">
        <UIcon v-if="i" name="i-lucide-chevron-right" class="size-3.5 sep" />
        <span v-if="i === crumbs.length - 1" aria-current="page" class="cur">{{ c.label }}</span>
        <NuxtLink v-else :to="c.to!" class="seg">{{ c.label }}</NuxtLink>
      </template>
    </nav>
    <div class="right"><ClientOnly><UColorModeButton /></ClientOnly></div>
  </header>
</template>

<style scoped>
.hdr { position: sticky; top: 0; z-index: 20; display: flex; align-items: center; gap: 16px; height: 52px; padding: 0 20px; background: color-mix(in oklab, var(--sk-ground) 92%, transparent); backdrop-filter: blur(8px); border-bottom: 1px solid var(--sk-line); }
.crumbs { display: flex; align-items: center; gap: 6px; font-size: 13px; color: var(--sk-ink2); min-width: 0; white-space: nowrap; overflow: hidden; }
.crumbs a { color: inherit; text-decoration: none; min-width: 0; overflow: hidden; text-overflow: ellipsis; } .crumbs a:hover { color: var(--sk-ink); text-decoration: underline; text-underline-offset: 3px; }
.cur { color: var(--sk-ink); font-weight: 600; flex: none; } .sep { opacity: .45; flex: none; }
.menu { flex: none; display: grid; place-items: center; width: 40px; height: 40px; margin-left: -10px; border: 0; border-radius: var(--sk-radius); background: none; color: var(--sk-ink); cursor: pointer; }
.menu:hover { background: var(--sk-sunk); }
.right { margin-left: auto; display: flex; align-items: center; gap: 8px; flex: none; }
</style>
