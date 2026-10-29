<script setup lang="ts">
// Interrupteur d'arrêt : un seul geste suspend les agents, un seul les rétablit. Sur un cœur, l'état est celui du cœur (`snapshot.agents`) :
// pendant l'envoi le bouton montre « … », jamais un état supposé. La portée est dite : aucune nouvelle session ne démarre,
// les sessions déjà en cours terminent.
const { agentsOn, agentsBusy, setAgents, gw } = useConsole();
// La démo simule un arrêt à leur prochain tour ; un vrai cœur ne fait que fermer la porte aux nouvelles sessions.
const scope = computed(() => (gw.live.value ? "Aucune nouvelle session ne démarre ; les sessions déjà en cours terminent." : "Rien ne démarre ; les sessions s'arrêtent à leur prochain tour."));
const toast = useToast();
const failed = (message: string) => toast.add({ title: "Le cœur n'a pas changé l'état des agents", description: message, icon: "i-lucide-triangle-alert", color: "warning" });
async function apply(on: boolean, undo = false) {
  const receipt = await setAgents(on);
  if (receipt && !receipt.ok) return failed(receipt.error.message);
  toast.add(on
    ? { title: undo ? "Suspension annulée" : "Agents relancés", description: gw.live.value ? "Les nouvelles sessions peuvent de nouveau démarrer." : "Les sessions en file reprennent.", icon: "i-lucide-play", color: "success" }
    : { title: "Agents suspendus", description: scope.value, icon: "i-lucide-octagon-pause", color: "error", actions: [{ label: "Annuler", onClick: () => { void apply(true, true); } }] });
}
const flip = () => { if (!agentsBusy.value) void apply(!agentsOn.value); };
</script>

<template>
  <UTooltip :text="agentsBusy ? 'En attente de l\'état du cœur…' : agentsOn ? (gw.live.value ? 'Suspendre les agents : aucune nouvelle session ne démarre, celles en cours terminent' : 'Cliquer pour suspendre tous les agents') : 'Relancer les agents'">
    <button type="button" role="switch" aria-label="Agents" :aria-checked="agentsOn" :aria-busy="agentsBusy || undefined" :disabled="agentsBusy" class="ks" :data-on="agentsOn || undefined" :data-busy="agentsBusy || undefined" @click="flip">
      <span class="track"><span class="knob" /></span>
      <span class="lbl">{{ agentsBusy ? "Agents : …" : agentsOn ? "Agents : actifs" : "Agents : suspendus" }}</span>
    </button>
  </UTooltip>
</template>

<style scoped>
.ks { display: inline-flex; align-items: center; gap: 9px; height: 32px; padding: 0 12px 0 8px; border: 1px solid var(--sk-bad); border-radius: 99px; background: color-mix(in oklab, var(--sk-bad) 14%, transparent); color: var(--sk-bad); font: 600 12.5px var(--sk-font-ui); cursor: pointer; transition: background .15s, border-color .15s, color .15s; }
.ks[data-on] { border-color: var(--sk-line2); background: var(--sk-surface); color: var(--sk-ink); }
.ks:hover { filter: brightness(.97); }
.ks[data-busy] { opacity: .7; cursor: progress; border-color: var(--sk-line2); background: var(--sk-surface); color: var(--sk-ink2); }
.ks[data-busy] .track { background: var(--sk-line2); }
.track { position: relative; width: 28px; height: 16px; border-radius: 99px; background: var(--sk-bad); transition: background .15s; }
.ks[data-on] .track { background: var(--sk-ok); }
.knob { position: absolute; top: 2px; left: 2px; width: 12px; height: 12px; border-radius: 99px; background: var(--sk-raised); transition: transform .18s cubic-bezier(.2, .8, .2, 1); }
.ks[data-on] .knob { transform: translateX(12px); }
@media (max-width: 900px) { .lbl { display: none; } .ks { padding: 0 8px; } }
</style>
