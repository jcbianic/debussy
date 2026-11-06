<script setup lang="ts">
const route = useRoute();
const { gw } = useConsole();
const groups = [
  { label: "Instance", items: [
    { label: "Général", icon: "i-lucide-info", to: "/instance" },
    { label: "Apparence", icon: "i-lucide-palette", to: "/instance?s=skin" },
    { label: settingsTab("profiles").label, icon: "i-lucide-shield-check", to: settingsTab("profiles").to },
    { label: "Extensions", icon: "i-lucide-puzzle", to: "/instance?s=ext" },
    { label: L.switches.page, icon: "i-lucide-toggle-right", to: "/instance/switches" },
  ] },
  { label: "Ressources", items: [
    { label: gw.has("consumption") ? L.quota.pageWithConsumption : L.quota.page, icon: "i-lucide-gauge", to: "/instance/quota" },
    { label: "Machine", icon: "i-lucide-cpu", to: "/instance/machine" },
    { label: "Versions et déploiement", icon: "i-lucide-git-branch", to: "/instance/versions" },
  ] },
];
const current = (to: string) => {
  const [path, q] = to.split("?s=");
  if (route.path !== path) return false;
  return (route.query.s ?? "general") === (q ?? "general");
};
</script>

<template>
  <div class="wrap">
    <nav class="sub" aria-label="Réglages">
      <section v-for="g in groups" :key="g.label">
        <p class="cap">{{ g.label }}</p>
        <NuxtLink v-for="i in g.items" :key="i.to" :to="i.to" class="it" :aria-current="current(i.to) ? 'page' : undefined">
          <UIcon :name="i.icon" class="size-4" />{{ i.label }}
        </NuxtLink>
      </section>
    </nav>
    <div class="body"><NuxtPage /></div>
  </div>
</template>

<style scoped>
.wrap { display: grid; grid-template-columns: 232px minmax(0, 1fr); min-height: calc(100dvh - 52px); }
.sub { padding: 20px 12px; border-right: 1px solid var(--sk-line); display: flex; flex-direction: column; gap: 18px; position: sticky; top: 52px; align-self: start; height: calc(100dvh - 52px); }
.cap { margin: 0 10px 6px; font: 600 10.5px/1 var(--sk-font-mono); letter-spacing: .1em; text-transform: uppercase; color: var(--sk-ink3); }
.it { display: flex; align-items: center; gap: 10px; padding: 7px 10px; border-radius: var(--sk-radius); color: var(--sk-ink2); font-size: 13.5px; text-decoration: none; }
.it:hover { background: var(--sk-sunk); color: var(--sk-ink); }
.it[aria-current] { background: var(--sk-sunk); color: var(--sk-ink); font-weight: 600; box-shadow: inset 0 0 0 1px var(--sk-line2); }
.body { min-width: 0; }
@media (max-width: 900px) { .wrap { grid-template-columns: 1fr; } .sub { position: static; height: auto; flex-direction: row; flex-wrap: wrap; border-right: 0; border-bottom: 1px solid var(--sk-line); } }
</style>
