<script setup lang="ts">
// L'onglet Parler d'un superviseur (SUP-16, P1) : son fil (SupervisionThread) et le compositeur (SupervisionComposer, déposé dans sa
// boîte : personne n'est réveillé ; réveils coupés, il dit que le message attendra) ; à côté, sa boîte, son mémo et ses escalades restées
// non lues chez le Board Master. Au téléphone : le fil et le compositeur d'abord, puis sa boîte et son mémo.
import type { SupervisionView } from "../../../contract-guildery/supervision";
import { boxNote, unreadEscalations } from "~/utils/supervisionBoard";
import { hhmmLocal } from "~/utils/cards";

const props = defineProps<{ view: SupervisionView; id: string; now: number }>();
const { sending, send } = useSupervision({ poll: false });
const toast = useToast();
const inst = computed(() => props.view.instances.find((i) => i.id === props.id));
const escalations = computed(() => unreadEscalations(props.view, props.id));
const bmOff = computed(() => !["idle", "running"].includes(props.view.boardMaster.state));

async function onSend(to: string, text: string, done: (ok: boolean, message: string) => void) {
  const r = await send(to, text);
  if (r.ok) {
    toast.add({ title: `Déposé pour ${to === "boardmaster" ? "le Board Master" : to}`, description: "Il le lira à son prochain réveil.", color: "success", icon: "i-lucide-inbox" });
    done(true, "");
  } else done(false, r.error.message);
}
</script>

<template>
  <div v-if="inst" class="talk">
    <section class="thread">
      <h3>Fil avec {{ id }}</h3>
      <ControlSupervisionThread v-if="inst.threads.length" :messages="inst.threads" :now="now" />
      <p v-else class="muted">Aucun échange encore.</p>
      <ControlSupervisionComposer v-if="!inst.retiredAt" :key="id" :view="view" :sending="sending" :initial-to="id" @send="onSend" />
      <p v-else class="muted">{{ id }} est retiré : écris au Board Master, ou au task-master vivant de la carte.</p>
    </section>
    <aside class="side">
      <h3>Sa boîte</h3>
      <p>{{ boxNote(view, id) }}</p>
      <h3>Son mémo<template v-if="inst.memo"> · <span class="num">{{ hhmmLocal(inst.memo.at) }}</span></template></h3>
      <p class="memo">{{ inst.memo?.text ?? "Pas de mémo." }}</p>
      <h3>Ses escalades</h3>
      <p v-for="(m, k) in escalations" :key="k"><span class="num">{{ hhmmLocal(m.at) }}</span> · au Board Master : {{ m.text }} <span class="muted">Non lue{{ bmOff ? " : le Board Master n'est pas en service." : "." }}</span></p>
      <p v-if="!escalations.length" class="muted">Aucune escalade en attente.</p>
    </aside>
  </div>
</template>

<style scoped>
.talk { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr); gap: 20px; font-size: 13px; }
.thread { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
.side { padding-left: 20px; border-left: 1px solid var(--sk-line); min-width: 0; }
h3 { margin: 0 0 6px; font: 600 11.5px var(--sk-font-mono); letter-spacing: .1em; text-transform: uppercase; color: var(--sk-ink2); }
.side h3:not(:first-child) { margin-top: 14px; }
.side p { margin: 0 0 6px; line-height: 1.5; }
.memo { white-space: pre-wrap; overflow-wrap: anywhere; }
.muted { color: var(--sk-ink3); }
@media (max-width: 760px) {
  .talk { grid-template-columns: 1fr; }
  .side { padding-left: 0; border-left: 0; border-top: 1px solid var(--sk-line); padding-top: 12px; }
}
</style>
