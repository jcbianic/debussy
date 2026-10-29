<script setup lang="ts">
const route = useRoute();
const dock = useChatDock();
const { gw, vThreads, card, agentsSwitch } = useConsole();
const cardId = useCardRoute();
const dev = import.meta.dev;
const mock = computed(() => useState("data-source").value === "mock");
const { search } = useOverlays();
const nav = useNav();
const waiting = computed(() => vThreads.value.filter((t) => t.state === "waiting-you").length);

// Tout part d'Accueil. Les pages d'instance passent par le nom de l'instance, les sessions par le Panneau de contrôle.
const crumbs = computed(() => {
  const p = route.path.split("/").filter(Boolean);
  const out: { label: string; to?: string; ctx?: string }[] = [{ label: "Accueil", to: "/" }];
  const [a, b, c] = p;
  const kindLabel = (k: string) => (k === "self" ? "Auto-amélioration" : "Production");
  if (a === "board" && b === "tasks" && c) { const k = card(c)?.context === "self" ? "self" : "production"; out.push({ label: kindLabel(k), to: `/board/${k}`, ctx: card(c)?.context }, { label: c }); }
  else if (a === "board") out.push({ label: kindLabel(b ?? "production") });
  else if (a === "conversations") out.push({ label: "Conversations" });
  else if (a === "control") out.push({ label: "Panneau de contrôle" });
  else if (a === "sessions") { out.push({ label: "Panneau de contrôle", to: "/control" }); if (b) out.push({ label: b }); }
  else if (a === "instance") {
    // Même arborescence que la sous-navigation de Réglages : Accueil › Réglages › groupe › page.
    out.push({ label: "Réglages", to: "/instance" });
    const res: Record<string, string> = { quota: "Quota et consommation", machine: "Machine", versions: "Versions et déploiement" };
    const gen: Record<string, string> = { skin: "Apparence", profiles: "Profils de session", ext: "Extensions" };
    if (b) out.push({ label: "Ressources", to: "/instance/quota" }, { label: res[b] ?? b });
    else out.push({ label: "Instance", to: "/instance" }, { label: gen[String(route.query.s ?? "")] ?? "Général" });
  }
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
        <NuxtLink v-else :to="c.to!" class="seg"><span class="lbl">{{ c.label }}</span><ContextChip v-if="c.ctx" :context="c.ctx" size="sm" /></NuxtLink>
      </template>
    </nav>

    <!-- En production, « simulé » est presque toujours une URL du cœur oubliée : la pastille doit se voir. -->
    <span v-if="mock" class="sim" :class="!dev && 'prod'" :role="dev ? undefined : 'alert'" :title="dev ? 'Le cœur n\'est pas branché : données de démonstration' : 'Console de production sans cœur : CONSOLE_CORE_URL est probablement oubliée'">{{ dev ? "Données simulées" : "Données simulées : cœur non branché" }}</span>

    <div class="right">
      <UTooltip text="Rechercher" :kbds="['meta', 'K']"><UButton icon="i-lucide-search" variant="ghost" color="neutral" aria-label="Rechercher" @click="search = true" /></UTooltip>
      <HeaderVitals />
      <KillSwitch v-if="agentsSwitch" />
      <UTooltip v-if="gw.has('conversations')" :text="waiting ? `Volet de discussion · ${waiting} attendent ta réponse` : 'Volet de discussion avec les agents'">
        <UButton icon="i-lucide-panel-right-open" variant="ghost" color="neutral" aria-label="Ouvrir le volet de discussion avec les agents" @click="dock.show()" />
      </UTooltip>
    </div>
  </header>
</template>

<style scoped>
.hdr { position: sticky; top: 0; z-index: 20; display: flex; align-items: center; gap: 16px; height: 52px; padding: 0 20px; background: color-mix(in oklab, var(--sk-ground) 92%, transparent); backdrop-filter: blur(8px); border-bottom: 1px solid var(--sk-line); }
.crumbs { display: flex; align-items: center; gap: 6px; font-size: 13px; color: var(--sk-ink2); min-width: 0; white-space: nowrap; overflow: hidden; }
.crumbs a { color: inherit; text-decoration: none; min-width: 0; overflow: hidden; text-overflow: ellipsis; } .crumbs a:hover { color: var(--sk-ink); text-decoration: underline; text-underline-offset: 3px; }
.crumbs a.seg { display: inline-flex; align-items: center; gap: 8px; } .crumbs a.seg .lbl { min-width: 0; overflow: hidden; text-overflow: ellipsis; } .crumbs a.seg > :not(.lbl) { flex: none; } .crumbs a.seg:hover { text-decoration: none; } .crumbs a.seg:hover > :first-child { text-decoration: underline; }
.cur { color: var(--sk-ink); font-weight: 600; flex: none; } .sep { opacity: .45; flex: none; }
.menu { flex: none; display: grid; place-items: center; width: 40px; height: 40px; margin-left: -10px; border: 0; border-radius: var(--sk-radius); background: none; color: var(--sk-ink); cursor: pointer; }
.menu:hover { background: var(--sk-sunk); }
.sim { flex: none; padding: 2px 10px; border: 1px solid var(--sk-warn); border-radius: 99px; color: var(--sk-warn); font: 600 11.5px/18px var(--sk-font-mono); letter-spacing: .02em; }
.sim.prod { border-color: var(--sk-bad); background: var(--sk-bad-solid); color: var(--sk-bad-on); }
.right { margin-left: auto; display: flex; align-items: center; gap: 8px; flex: none; }
</style>
