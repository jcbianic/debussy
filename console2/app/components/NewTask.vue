<script setup lang="ts">
// FAB + modale : décrire un problème depuis n'importe quel écran. Le cœur cadre le problème et rend une proposition à trancher.
const { newTask } = useOverlays();
const dock = useChatDock();
const { gw, addProblem, contexts, context } = useConsole();
const route = useRoute();
const toast = useToast();
const onCard = useCardRoute(); // sur une page de carte, le bouton vit dans la sidebar
const text = ref("");
const failure = ref("");
const canSend = computed(() => gw.can("problem"));
// Où naît la tâche : un contexte de production déclaré par l'instance (Tempo…), ou Self (l'auto-amélioration du Guildery).
const prod = computed(() => contexts.value.filter((c) => c.id !== "self"));
const target = ref("self");
const options = computed(() => [{ label: "Auto-amélioration (Guildery)", value: "self" }, ...prod.value.map((c) => ({ label: c.label, value: c.id }))]);
const targetLabel = computed(() => options.value.find((o) => o.value === target.value)?.label ?? "");
// À l'ouverture : le contexte actif s'il est de production, sinon l'unique contexte de production quand on est sur le board de production, sinon Self.
// Rouverte après un échec : le produit choisi reste (`kept`).
let kept = false;
watch(newTask, (open) => {
  if (!open || kept) { kept = false; return; }
  const active = prod.value.find((c) => c.id === context.value);
  const only = route.path.startsWith("/board/production") && prod.value.length === 1 ? prod.value[0] : undefined;
  target.value = (active ?? only)?.id ?? "self";
});
// Optimiste : la modale se ferme au clic, le toast « Envoi au cadrage… » devient « Tâche <id> créée » au reçu ;
// un refus ou une panne rouvre la modale avec le texte saisi (ajouté devant ce qui a été tapé depuis) et l'alerte.
const { sending, submit: send } = createNewTaskSubmit({
  send: (description, to) => addProblem(description, to),
  close: () => { failure.value = ""; text.value = ""; newTask.value = false; },
  restore: (typed, to, error) => { text.value = text.value.trim() ? `${typed}\n\n${text.value}` : typed; failure.value = error; if (!newTask.value) { kept = true; target.value = to; newTask.value = true; } },
  pending: (to) => {
    const where = to === "self" ? "" : ` · ${options.value.find((o) => o.value === to)?.label ?? to}`;
    const id = `new-task-${Date.now()}`;
    toast.add({ id, title: "Envoi au cadrage…", description: `La tâche part au cœur${where}.`, icon: "i-lucide-loader-circle", color: "neutral", duration: 0, close: false, progress: false, ui: { icon: "animate-spin" } });
    return {
      created: (task) => toast.update(id, { title: task ? `Tâche ${task} créée` : "Tâche créée", description: `Une session de cadrage démarre${where}.`, icon: "i-lucide-check", color: "success", close: true, progress: true, ui: { icon: "" }, ...(task ? { actions: [{ label: "Ouvrir", to: `/board/tasks/${task}` }] } : {}) }),
      dismiss: () => toast.remove(id),
    };
  },
});
const submit = () => send(text.value, target.value);
defineShortcuts({ meta_j: () => canSend.value && (newTask.value = true) });
</script>

<template>
  <UTooltip v-if="canSend && !onCard" text="Nouvelle tâche" :kbds="['meta', 'J']" :content="{ side: 'left' }">
    <button type="button" class="fab" :class="{ shifted: dock.open.value }" aria-label="Nouvelle tâche" @click="newTask = true"><UIcon name="i-lucide-plus" class="size-6" /></button>
  </UTooltip>

  <UModal v-if="canSend" v-model:open="newTask" title="Nouvelle tâche" description="Décris le problème en quelques phrases : une session de cadrage en fait une proposition à trancher.">
    <template #body>
      <div class="f">
        <UFormField v-if="prod.length" label="Pour quel produit" :help="target === 'self' ? 'La carte va sur le tableau d\'auto-amélioration.' : `La carte va sur le tableau de production de ${targetLabel}.`"><USelect v-model="target" :items="options" class="w-full" /></UFormField>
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
</style>
