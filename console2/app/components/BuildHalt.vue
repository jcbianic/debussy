<script setup lang="ts">
// L'orchestre à l'arrêt (operating/NO_BUILD), dit et relancé depuis le board : sans lui, les cartes avec un Go restent en « Go transmis » et rien
// n'explique pourquoi (le header ne montre que le rythme). L'état est celui du cœur (`useSwitches`), le geste le même que Réglages › Interrupteurs ;
// relancer ne se confirme pas, comme là-bas.
import type { Receipt } from "@contract";
import { SWITCHES, buildHalt, switchCommand } from "~/utils/switches";

const { view, busy, act, can } = useSwitches();
const halt = computed(() => buildHalt(view.value));
const sending = computed(() => busy.value.build === true);
const toast = useToast();
const since = (iso?: string) => (iso ? new Date(iso).toLocaleString("fr-FR", { weekday: "short", hour: "2-digit", minute: "2-digit" }) : "");
async function resume() {
  const r: Receipt = await act("build", switchCommand("build", true));
  toast.add(r.ok ? { title: SWITCHES.build.resume, icon: "i-lucide-check", color: "success" } : { title: L.switches.failed, description: r.error.message, icon: "i-lucide-triangle-alert", color: "warning" });
}
</script>

<template>
  <p v-if="halt" class="stop" role="alert">
    <UIcon name="i-lucide-octagon-pause" class="size-4" />
    <span><b>{{ SWITCHES.build.label }} à l'arrêt</b> : aucune carte ne démarre, même avec un Go.<template v-if="halt.text"> {{ halt.text }}</template><template v-if="halt.since"> · {{ L.switches.since(since(halt.since)) }}</template></span>
    <UButton v-if="can('switch-set')" :label="SWITCHES.build.resume" icon="i-lucide-play" size="sm" color="warning" :loading="sending" @click="resume" />
  </p>
</template>

<style scoped>
.stop { display: flex; align-items: center; gap: 10px; margin: 0; padding: 8px 12px; border: 1px solid var(--sk-bad); border-radius: var(--sk-radius); background: color-mix(in oklab, var(--sk-bad) 12%, transparent); color: var(--sk-ink); font-size: 13px; }
.stop > :first-child { flex: none; color: var(--sk-bad); }
.stop > span { flex: 1; min-width: 0; }
.stop > :last-child { flex: none; }
</style>
