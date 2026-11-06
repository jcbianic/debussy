<script setup lang="ts">
// Le contexte filtre tout ce que la barre montre (compteurs, board de production), les sessions et les fils.
// Raccourcis : C puis 0 (tous), puis 1, 2… dans l'ordre des contextes déclarés.
defineProps<{ collapsed?: boolean }>();
const { context, contexts, contextInfo, agentsSwitch, contextAgents, setContextAgents } = useConsole();
type Ctx = string;
const order: { id: string; label: string; hint: string }[] = [{ id: "all", label: "Tous les contextes", hint: "Aucun filtre" }, ...contexts.value];
const set = (id: Ctx) => (context.value = id);
const toast = useToast();
// L'interrupteur du contexte : suspend (ou relance) ses seules nouvelles sessions, à côté de l'interrupteur global du header.
async function toggle(id: string, label: string) {
  const r = await setContextAgents(id, contextAgents(id).ownOff);
  if (r && !r.ok) toast.add({ title: "Le cœur n'a pas changé l'état des agents du contexte", description: r.error.message, icon: "i-lucide-triangle-alert", color: "warning" });
  else toast.add({ title: contextAgents(id).ownOff ? `Agents suspendus : ${label}` : `Agents relancés : ${label}`, icon: contextAgents(id).ownOff ? "i-lucide-octagon-pause" : "i-lucide-play", color: contextAgents(id).ownOff ? "error" : "success" });
}
const items = computed(() => [
  order.map((c, i) => ({ label: c.label, description: c.hint, kbds: ["C", String(i)], type: "checkbox" as const, checked: context.value === c.id, onUpdateChecked: () => set(c.id) })),
  ...(agentsSwitch.value && contexts.value.length > 1
    ? [contexts.value.map((c) => ({ label: contextAgents(c.id).ownOff ? `Relancer les agents · ${c.label}` : `Suspendre les agents · ${c.label}`, icon: contextAgents(c.id).ownOff ? "i-lucide-play" : "i-lucide-octagon-pause", onSelect: () => { void toggle(c.id, c.label); } }))]
    : []),
]);
defineShortcuts(Object.fromEntries(order.map((c, i) => [`c-${i}`, () => set(c.id)])));
const name = computed(() => contextInfo.value?.label ?? "Tous");
</script>

<template>
  <UDropdownMenu :items="items" :content="{ side: collapsed ? 'right' : 'bottom', align: 'start' }">
    <button type="button" class="ctx" :class="{ mini: collapsed }" :aria-label="`Contexte : ${name}. Changer de contexte`">
      <i class="dot" :style="{ background: contextInfo?.color ?? 'var(--sk-rail-ink2)' }" />
      <template v-if="!collapsed">
        <span class="txt"><small>Contexte</small><b>{{ name }}</b></span>
        <span class="keys" aria-hidden="true"><UKbd value="C" /></span>
        <UIcon name="i-lucide-chevrons-up-down" class="size-4 opacity-60" />
      </template>
    </button>
  </UDropdownMenu>
</template>

<style scoped>
.ctx { display: flex; align-items: center; gap: 10px; width: 100%; padding: 7px 10px; border: 1px solid var(--sk-rail-line); border-radius: var(--sk-radius); background: var(--sk-rail-on); color: var(--sk-rail-ink); font: inherit; text-align: left; cursor: pointer; }
.ctx:hover { border-color: color-mix(in oklab, var(--sk-rail-ink) 35%, transparent); }
.ctx.mini { justify-content: center; padding: 9px 0; }
.dot { flex: none; width: 10px; height: 10px; border-radius: 99px; box-shadow: 0 0 0 3px color-mix(in oklab, currentColor 14%, transparent); }
.txt { flex: 1; min-width: 0; display: flex; flex-direction: column; line-height: 1.15; }
.txt small { font: 600 10.5px var(--sk-font-mono); letter-spacing: .1em; text-transform: uppercase; color: var(--sk-rail-ink2); }
.txt b { font-size: 14px; font-weight: 600; }
.keys { opacity: .8; }
</style>
