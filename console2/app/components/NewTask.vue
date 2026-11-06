<script setup lang="ts">
import type { ProductionContextView } from "../../contract-guildery/production";
import { cardModeFor, ideaScreen, type CardMode } from "~/utils/newTask";
// FAB + modale : décrire un problème depuis n'importe quel écran. Le cœur cadre le problème et rend une proposition à trancher.
const { newTask, newTaskFrom, openNewTask } = useOverlays();
const dock = useChatDock();
const { gw, snap, addProblem, contexts, context, card } = useConsole();
const route = useRoute();
const toast = useToast();
const onCard = useCardRoute(); // sur une page de carte, le bouton vit dans la sidebar
const text = ref("");
const failure = ref("");
// La page d'où s'ouvre la modale, jointe à la tâche pour Self ; `close` ne la vide pas, pour qu'un envoi refusé qui rouvre la modale la garde.
const from = ref("");
const canSend = computed(() => gw.can("problem"));
// Où naît la tâche : un contexte de production déclaré par l'instance (Tempo…), ou Self (l'auto-amélioration du Guildery). Des onglets à
// leur couleur, Self d'abord ; ⌥1, ⌥2, ⌥3 les choisissent, la modale ouverte (même dans la zone de texte).
const prod = computed(() => contexts.value.filter((c) => c.id !== "self"));
const target = ref("self");
const tabs = computed(() => [
  { value: "self", label: contexts.value.find((c) => c.id === "self")?.label ?? "Self", color: contexts.value.find((c) => c.id === "self")?.color ?? "var(--sk-accent)" },
  ...prod.value.map((c) => ({ value: c.id, label: c.label, color: c.color })),
]);
const targetLabel = computed(() => tabs.value.find((o) => o.value === target.value)?.label ?? "");
// Le mode de la carte, par idée : proposé pour tout board qui a un mode des cartes (Self, un contexte câblé comme Inklyne), c'est-à-dire quand
// la passerelle sert le `cards` du contexte de la cible, le même que le sélecteur de l'en-tête du board, qui donne la valeur par défaut.
// Présélectionné sur celui du board de la cible à chaque ouverture ou changement d'onglet.
const boardCards = computed(() => ((snap.value?.contexts ?? []) as ProductionContextView[]).find((c) => c.id === target.value)?.cards);
const cardMode = ref<CardMode>("classic");
const CARD_MODES = [
  { value: "classic", label: "Classique", icon: "i-lucide-user-round", hint: "Le cadrage passe par AIOps, comme avant." },
  { value: "orchestrated", label: "Orchestrée", icon: "i-lucide-workflow", hint: "Une session dédiée cadre, construit et te tient au courant dans l'onglet Échanges." },
] as const;
const chooseMode = computed(() => boardCards.value !== undefined);
// Le dernier contexte envoyé, retenu en préférence : il sert quand l'écran n'en porte pas (utils/newTask.ts, newTaskContext).
const last = usePref<string>("debussy-new-task-context", "");
// À l'ouverture : l'onglet que dicte l'origine (« + » d'un board, FAB, sidebar ou ⌘J). Rouverte après un échec : le produit choisi reste (`kept`).
let kept = false;
watch(newTask, (open) => {
  if (!open) { newTaskFrom.value = { from: "screen" }; return; }
  if (kept) { kept = false; return; }
  from.value = ideaScreen(route.path, route.query.vue);
  const screen = screenContext({ path: route.path, card: onCard.value ? card(onCard.value)?.context : undefined, filter: context.value });
  target.value = newTaskContext(newTaskFrom.value, { known: tabs.value.map((t) => t.value), screen, last: last.value || undefined });
  cardMode.value = boardCards.value ?? "classic";
});
// Changer d'onglet reprend le mode du board de la cible.
watch(target, () => { cardMode.value = boardCards.value ?? "classic"; });
// Optimiste : la modale se ferme au clic, le toast « Envoi au cadrage… » devient « Tâche <id> créée » au reçu ;
// un refus ou une panne rouvre la modale avec le texte saisi (ajouté devant ce qui a été tapé depuis) et l'alerte.
const { sending, submit: send } = createNewTaskSubmit({
  send: (description, to, mode) => addProblem(description, to, mode, from.value || undefined),
  close: () => { failure.value = ""; text.value = ""; newTask.value = false; },
  restore: (typed, to, error) => { text.value = text.value.trim() ? `${typed}\n\n${text.value}` : typed; failure.value = error; if (!newTask.value) { kept = true; target.value = to; newTask.value = true; } },
  pending: (to) => {
    const where = to === "self" ? "" : ` · ${tabs.value.find((o) => o.value === to)?.label ?? to}`;
    const id = `new-task-${Date.now()}`;
    toast.add({ id, title: "Envoi au cadrage…", description: `La tâche part au cœur${where}.`, icon: "i-lucide-loader-circle", color: "neutral", duration: 0, close: false, progress: false, ui: { icon: "animate-spin" } });
    return {
      created: (task) => toast.update(id, { title: task ? `Tâche ${task} créée` : "Tâche créée", description: `Une session de cadrage démarre${where}.`, icon: "i-lucide-check", color: "success", close: true, progress: true, ui: { icon: "" }, ...(task ? { actions: [{ label: "Ouvrir", to: `/board/tasks/${task}` }] } : {}) }),
      dismiss: () => toast.remove(id),
    };
  },
});
const submit = () => { if (text.value.trim() && !sending.value) last.value = target.value; void send(text.value, target.value, cardModeFor(target.value, cardMode.value, boardCards.value)); };
const pick = (i: number) => { const t = tabs.value[i]; if (newTask.value && prod.value.length && t) target.value = t.value; };
defineShortcuts({
  meta_j: () => canSend.value && openNewTask({ from: "screen" }),
  alt_1: { usingInput: true, handler: () => pick(0) },
  alt_2: { usingInput: true, handler: () => pick(1) },
  alt_3: { usingInput: true, handler: () => pick(2) },
});
</script>

<template>
  <UTooltip v-if="canSend && !onCard" text="Nouvelle tâche" :kbds="['meta', 'J']" :content="{ side: 'left' }">
    <button type="button" class="fab" :class="{ shifted: dock.open.value }" aria-label="Nouvelle tâche" @click="openNewTask({ from: 'fab' })"><UIcon name="i-lucide-plus" class="size-6" /></button>
  </UTooltip>

  <UModal v-if="canSend" v-model:open="newTask" title="Nouvelle tâche" description="Décris le problème en quelques phrases : une session de cadrage en fait une proposition à trancher.">
    <template #body>
      <div class="f">
        <UFormField v-if="prod.length" label="Pour quel produit" :help="target === 'self' ? 'La carte va sur le tableau d\'auto-amélioration.' : `La carte va sur le tableau de production de ${targetLabel}.`">
          <div class="tabs" role="tablist" aria-label="Pour quel produit">
            <button v-for="(t, i) in tabs" :key="t.value" type="button" role="tab" class="tab" :aria-selected="target === t.value" :style="{ '--c': t.color }" @click="target = t.value">
              <i class="dot" aria-hidden="true" /><span>{{ t.label }}</span>
              <span v-if="i < 3" class="keys" aria-hidden="true"><UKbd value="alt" size="sm" /><UKbd :value="String(i + 1)" size="sm" /></span>
            </button>
          </div>
        </UFormField>
        <UFormField v-if="chooseMode" label="Mode de la carte" :help="CARD_MODES.find((m) => m.value === cardMode)?.hint">
          <div class="tabs" role="tablist" aria-label="Mode de la carte">
            <button v-for="m in CARD_MODES" :key="m.value" type="button" role="tab" class="tab" :aria-selected="cardMode === m.value" :style="{ '--c': 'var(--sk-accent)' }" @click="cardMode = m.value">
              <UIcon :name="m.icon" class="size-4" aria-hidden="true" /><span>{{ m.label }}</span>
            </button>
          </div>
        </UFormField>
        <UFormField v-if="from && target === 'self'" label="Page jointe">
          <div class="from">Depuis : {{ from }}<UButton icon="i-lucide-x" color="neutral" variant="ghost" size="xs" aria-label="Retirer la page jointe" @click="from = ''" /></div>
        </UFormField>
        <UFormField label="Ce qui ne va pas" required><UTextarea v-model="text" :rows="6" autofocus class="w-full" placeholder="Ex. : les revues restent muettes quand le diff est vide" @keydown.meta.enter.prevent="submit" /></UFormField>
        <VoiceMic v-model="text" />
        <UAlert v-if="failure" color="error" variant="subtle" icon="i-lucide-triangle-alert" title="Tâche refusée" :description="failure" />
      </div>
    </template>
    <template #footer>
      <UButton label="Envoyer au cadrage" icon="i-lucide-send" :disabled="!text.trim()" :loading="sending" @click="submit"><template #trailing><UKbd value="meta" /><UKbd value="enter" /></template></UButton>
      <UButton label="Annuler" color="neutral" variant="ghost" @click="newTask = false" />
    </template>
  </UModal>
</template>

<style scoped>
.fab { position: fixed; right: 24px; bottom: 24px; z-index: 30; display: grid; place-items: center; width: 56px; height: 56px; border: 0; border-radius: 99px; background: var(--sk-accent); color: var(--sk-on-accent); box-shadow: 0 10px 24px -8px color-mix(in oklab, var(--sk-accent) 70%, black), 0 2px 6px rgb(0 0 0 / .25); cursor: pointer; transition: transform .18s cubic-bezier(.2, .8, .2, 1), right .22s cubic-bezier(.2, .8, .2, 1); }
.fab:hover { transform: scale(1.06); } .fab:active { transform: scale(.97); }
.fab.shifted { right: min(448px, calc(100vw - 80px)); }
.f { display: flex; flex-direction: column; gap: 16px; }
.from { display: flex; align-items: center; gap: 6px; color: var(--sk-ink2); }
.tabs { display: flex; flex-wrap: wrap; gap: 6px; }
.tab { display: inline-flex; align-items: center; gap: 8px; padding: 6px 10px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: transparent; color: var(--sk-ink2); font: inherit; cursor: pointer; }
.tab .dot { width: 8px; height: 8px; border-radius: 99px; background: var(--c); }
.tab .keys { display: inline-flex; gap: 2px; opacity: .7; }
.tab[aria-selected="true"] { border-color: var(--c); background: color-mix(in oklab, var(--c) 16%, transparent); color: var(--sk-ink); font-weight: 600; box-shadow: inset 0 0 0 1px var(--c); }
</style>
