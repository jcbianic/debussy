<script setup lang="ts">
// L'orchestre (operating/NO_BUILD) sur chaque board, en marche ou à l'arrêt : un bandeau dit son état et porte le geste, comme Réglages › Interrupteurs.
// À l'arrêt, aucune carte ne démarre même avec un Go (le header ne montre que le rythme) : le bandeau le dit, avec le motif, et relance sans confirmation.
// En marche, l'arrêter se confirme sur place en deux temps (SWITCHES.build.confirm). L'état est celui du cœur (`useSwitches`), jamais supposé ;
// tant qu'il n'est pas lu, ou sur un cœur qui ne sert pas `switch-set`, rien.
import type { Receipt } from "@contract";
import { SWITCHES, buildHalt, switchCommand } from "~/utils/switches";

const { view, busy, act, can } = useSwitches();
const known = computed(() => !!view.value?.switches.some((s) => s.name === "build"));
const halt = computed(() => buildHalt(view.value));
const sending = computed(() => busy.value.build === true);
const asking = ref(false);
const toast = useToast();
const since = (iso?: string) => (iso ? new Date(iso).toLocaleString("fr-FR", { weekday: "short", hour: "2-digit", minute: "2-digit" }) : "");
async function set(enabled: boolean) {
  asking.value = false;
  const r: Receipt = await act("build", switchCommand("build", enabled));
  toast.add(r.ok ? { title: enabled ? SWITCHES.build.resume : SWITCHES.build.cut, icon: "i-lucide-check", color: "success" } : { title: L.switches.failed, description: r.error.message, icon: "i-lucide-triangle-alert", color: "warning" });
}
</script>

<template>
  <p v-if="known && can('switch-set')" class="bs" :data-off="halt ? true : undefined" :role="halt ? 'alert' : 'status'">
    <UIcon :name="halt ? 'i-lucide-octagon-pause' : 'i-lucide-play'" class="size-4" />
    <span v-if="halt"><b>{{ SWITCHES.build.label }} à l'arrêt</b> : aucune carte ne démarre, même avec un Go.<template v-if="halt.text"> {{ halt.text }}</template><template v-if="halt.since"> · {{ L.switches.since(since(halt.since)) }}</template></span>
    <span v-else-if="asking">{{ SWITCHES.build.confirm }}</span>
    <span v-else><b>{{ SWITCHES.build.label }}</b> : en marche, les cartes démarrent.</span>
    <template v-if="halt"><UButton :label="SWITCHES.build.resume" icon="i-lucide-play" size="sm" color="warning" :loading="sending" @click="set(true)" /></template>
    <template v-else-if="asking">
      <UButton :label="L.switches.cancel" variant="ghost" color="neutral" size="sm" @click="asking = false" />
      <UButton :label="L.switches.confirm" color="error" size="sm" :loading="sending" @click="set(false)" />
    </template>
    <UButton v-else :label="SWITCHES.build.cut" icon="i-lucide-octagon-pause" size="sm" color="neutral" variant="outline" :loading="sending" @click="asking = true" />
  </p>
</template>

<style scoped>
.bs { display: flex; align-items: center; gap: 10px; margin: 0; padding: 6px 12px; border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); background: var(--sk-sunk); color: var(--sk-ink2); font-size: 13px; }
.bs > :first-child { flex: none; color: var(--sk-ok); }
.bs > span { flex: 1; min-width: 0; }
.bs > :not(span):not(:first-child) { flex: none; }
.bs[data-off] { padding: 8px 12px; border-color: var(--sk-bad); background: color-mix(in oklab, var(--sk-bad) 12%, transparent); color: var(--sk-ink); }
.bs[data-off] > :first-child { color: var(--sk-bad); }
</style>
