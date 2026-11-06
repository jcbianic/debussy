<script setup lang="ts">
// Instance › Machine › Services : le commit sur lequel tourne la console, la passerelle, le cœur et le tick, face à la pointe de origin/main (useServicesVersions), et « Redémarrer » la console ou la passerelle (commande `services-restart`). Une confirmation d'abord ; désactivé, avec son motif, tant qu'un
// atterrissage tourne (landingBlock : la passerelle refuse de toute façon en 409, ici on explique) ; après le reçu, la page se recharge dès que /api/health répond de nouveau.
// Absent d'un cœur qui ne sert pas la commande (useSwitches().can). Le calcul est dans utils/services.ts.
import type { Receipt } from "@contract";
import type { ServiceUnit } from "../../contract-guildery/releases";
const { can, act, busy } = useSwitches();
const { cards } = useConsole();
const gw = useGateway();
const { view: versions } = useServicesVersions();
const buildId = useRuntimeConfig().public.buildId as string | undefined;
const rows = computed(() => serviceRows(versions.value, buildId));
const toast = useToast();
const served = computed(() => can("services-restart"));
const blocked = computed(() => landingBlock(cards.value));
const asking = ref<ServiceUnit | null>(null);
const restarting = ref(false);
const open = computed({ get: () => asking.value !== null, set: (v: boolean) => { if (!v) asking.value = null; } });
const sleep = (ms: number) => new Promise<void>((done) => setTimeout(done, ms));
async function restart() {
  const unit = asking.value;
  if (!unit) return;
  asking.value = null;
  const r: Receipt = await act("services", servicesCommand(unit));
  if (!r.ok) {
    toast.add({ title: L.services.failed, description: r.error.message, icon: "i-lucide-triangle-alert", color: "warning" });
    return;
  }
  restarting.value = true;
  toast.add({ title: L.services.done(L.services.unit[unit] ?? unit), description: L.services.back, icon: "i-lucide-check", color: "success" });
  if (await waitBack(healthProbe(() => gw.get<{ ok?: boolean; reason?: string }>("/api/health")), sleep)) location.reload();
  else {
    restarting.value = false;
    toast.add({ title: L.services.notBack, icon: "i-lucide-triangle-alert", color: "warning" });
  }
}
</script>

<template>
  <section v-if="served" class="svc" aria-labelledby="svc-h">
    <h2 id="svc-h">{{ L.services.title }}</h2>
    <p class="m">{{ L.services.intro }}</p>
    <p v-if="blocked" class="why" role="status"><UIcon name="i-lucide-plane-landing" class="size-4" />{{ blocked }}</p>
    <p class="latest" data-testid="services-remote"><span>{{ L.services.latest }} <small>({{ L.services.remoteHint }})</small></span><code>{{ remoteText(versions?.remote) }}</code></p>
    <ul class="rows">
      <li v-for="r in rows" :key="r.key" :data-testid="`services-${r.key}`">
        <div class="txt">
          <b>{{ L.services.unit[r.key] }}</b><small>{{ L.services.unitHint[r.key] }}</small>
          <span class="run">{{ L.services.runsOn }} <code>{{ r.commit ?? L.services.unavailable }}</code><em v-if="r.relation"> · {{ r.relation }}</em></span>
        </div>
        <UButton v-if="r.unit" :label="restarting || busy.services ? L.services.working : L.services.restart" icon="i-lucide-rotate-cw" color="neutral" variant="outline" size="sm"
                 :disabled="!!blocked || restarting || !!busy.services" :title="blocked ?? undefined" @click="asking = r.unit" />
      </li>
    </ul>
    <UModal v-model:open="open" :title="asking ? L.services.confirmTitle(L.services.unit[asking] ?? asking) : ''" :description="asking ? L.services.confirmText[asking] : ''">
      <template #footer>
        <UButton :label="L.services.cancel" color="neutral" variant="ghost" @click="asking = null" />
        <UButton :label="L.services.restart" icon="i-lucide-rotate-cw" color="warning" @click="restart" />
      </template>
    </UModal>
  </section>
</template>

<style scoped>
.svc h2 { margin: 0 0 12px; font: 600 12px/1 var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink2); }
.m { margin: 0 0 10px; font-size: 12.5px; color: var(--sk-ink3); }
.why { display: flex; align-items: center; gap: 8px; margin: 0 0 12px; padding: 9px 12px; border-radius: var(--sk-radius); background: color-mix(in oklab, var(--sk-warn) 14%, transparent); color: var(--sk-warn); font-size: 13px; font-weight: 600; }
.latest { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin: 0 0 8px; font-size: 13px; } .latest small { color: var(--sk-ink3); }
code { font-family: var(--sk-font-mono); font-size: 12.5px; } .run { font-size: 12.5px; color: var(--sk-ink2); } .run em { font-style: normal; color: var(--sk-ink3); }
.rows { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; }
.rows li { display: flex; align-items: center; justify-content: space-between; gap: 14px; flex-wrap: wrap; padding: 10px 0; border-top: 1px solid var(--sk-line); }
.txt { display: flex; flex-direction: column; gap: 2px; font-size: 13px; } .txt small { color: var(--sk-ink3); font-size: 12px; }
</style>
