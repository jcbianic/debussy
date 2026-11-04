<script setup lang="ts">
// Le sélecteur du header (proposition 2026-11-02-d1) : Pause · Lecture · Avance rapide, un seul contrôle toujours visible pour le rythme de l'instance.
// Un geste = la commande `pace-set` : la passerelle écrit operating/PAUSE et operating/budget.json ensemble. L'état affiché est celui que la passerelle
// relit de ces fichiers (`SwitchesView.pace`), jamais un état supposé : pendant l'envoi, le segment visé attend. « custom » (une consigne sur mesure
// de Réglages › Interrupteurs) n'allume aucun des trois. Pause et Avance rapide se confirment sur place, comme les interrupteurs.
// La bulle de confirmation est ANCRÉE au sélecteur (#anchor), jamais déclenchée par lui : en déclencheur (slot par défaut), le clic d'un segment
// ouvrait la bulle puis le clic du déclencheur la refermait aussitôt (open = !open, après le rendu) ; aucun pace-set ne partait (2026-11-04-d25).
import type { Receipt } from "@contract";
import type { PaceName } from "../../contract-guildery/releases";
import { PACES, PACE_CUSTOM, PACE_ORDER, haltOf, paceCommand, pacePick, paceTitle } from "~/utils/switches";

const { view, busy, act, can } = useSwitches();
const served = computed(() => can("pace-set"));   // une passerelle qui ne le sert pas : rien (le header garde l'interrupteur des agents)
const toast = useToast();
const now = computed(() => view.value?.pace ?? "play");
const sending = computed(() => busy.value.pace === true);
const asking = ref<PaceName | null>(null);
const when = (iso: string) => new Date(iso).toLocaleString("fr-FR", { weekday: "short", hour: "2-digit", minute: "2-digit" });
const quotaStop = computed(() => now.value === "pause" && !!view.value && haltOf(view.value)?.label === "Arrêt de quota");
const title = (p: PaceName) => (view.value ? paceTitle(p, view.value, when) : PACES[p].hint);

async function send(p: PaceName) {
  asking.value = null;
  const r: Receipt = await act("pace", paceCommand(p));
  toast.add(r.ok ? { title: PACES[p].done, icon: PACES[p].icon, color: p === "pause" ? "error" : p === "ff" ? "warning" : "success" }
    : { title: L.switches.failed, description: r.error.message, icon: "i-lucide-triangle-alert", color: "warning" });
}
function pick(p: PaceName) {
  const what = pacePick(p, now.value, sending.value);
  if (what === "ask") asking.value = p;
  else if (what === "send") void send(p);
}
</script>

<template>
  <UPopover v-if="served" :open="asking !== null" :content="{ align: 'end' }" @update:open="(o: boolean) => { if (!o) asking = null; }">
    <template #anchor>
      <div class="pace" role="radiogroup" aria-label="Rythme de la Guildery" :data-pace="now" :data-busy="sending || undefined" :title="now === 'custom' ? PACE_CUSTOM : undefined">
        <UTooltip v-for="p in PACE_ORDER" :key="p" :text="title(p)">
          <button type="button" role="radio" :class="`pc-${p}`" :aria-checked="now === p" :aria-label="PACES[p].label" :aria-expanded="PACES[p].confirm ? asking === p : undefined" :disabled="sending" @click="pick(p)">
            <UIcon :name="PACES[p].icon" class="size-4" />
            <span class="lbl">{{ p === "pause" && quotaStop ? "Arrêt de quota" : PACES[p].label }}</span>
          </button>
        </UTooltip>
      </div>
    </template>
    <template #content>
      <div v-if="asking" class="ask" role="alertdialog" :aria-label="PACES[asking].label">
        <p>{{ PACES[asking].confirm }}</p>
        <div class="row">
          <UButton :label="L.switches.cancel" variant="ghost" color="neutral" size="sm" @click="asking = null" />
          <UButton :label="L.switches.confirm" :color="asking === 'pause' ? 'error' : 'warning'" size="sm" :loading="sending" @click="send(asking)" />
        </div>
      </div>
    </template>
  </UPopover>
</template>

<style scoped>
.pace { display: inline-flex; align-items: center; gap: 2px; height: 32px; padding: 2px; border: 1px solid var(--sk-line2); border-radius: 99px; background: var(--sk-surface); }
.pace[data-pace="custom"] { border-style: dashed; }
.pace[data-busy] { opacity: .7; cursor: progress; }
button { display: inline-flex; align-items: center; gap: 6px; height: 26px; min-width: 28px; justify-content: center; padding: 0 8px; border: 0; border-radius: 99px; background: none; color: var(--sk-ink2); font: 600 12.5px var(--sk-font-ui); cursor: pointer; transition: background .15s, color .15s; }
button:disabled { cursor: progress; }
button:hover:not([aria-checked="true"]):not(:disabled) { background: var(--sk-sunk); color: var(--sk-ink); }
button:not([aria-checked="true"]) .lbl { display: none; }
.pc-pause[aria-checked="true"] { background: color-mix(in oklab, var(--sk-bad) 16%, transparent); color: var(--sk-bad); }
.pc-play[aria-checked="true"] { background: color-mix(in oklab, var(--sk-ok) 16%, transparent); color: var(--sk-ok); }
.pc-ff[aria-checked="true"] { background: color-mix(in oklab, var(--sk-warn) 18%, transparent); color: var(--sk-warn); }
.ask { max-width: 300px; padding: 12px; font-size: 13px; color: var(--sk-ink); }
.ask .row { display: flex; justify-content: flex-end; gap: 8px; margin-top: 10px; }
@media (max-width: 900px) { button[aria-checked="true"] .lbl { display: none; } }
</style>
