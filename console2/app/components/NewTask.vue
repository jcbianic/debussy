<script setup lang="ts">
// FAB + modale : décrire un problème depuis n'importe quel écran. Le cœur cadre le problème et rend une proposition à trancher.
const { newTask } = useOverlays();
const dock = useChatDock();
const { gw, addProblem, contexts, context } = useConsole();
const route = useRoute();
const toast = useToast();
const onCard = useCardRoute(); // sur une page de carte, le bouton vit dans la sidebar
const text = ref("");
const sending = ref(false);
const failure = ref("");
const canSend = computed(() => gw.can("problem"));
// Où naît la tâche : un contexte de production déclaré par l'instance (Tempo…), ou Self (l'auto-amélioration du Guildery).
const prod = computed(() => contexts.value.filter((c) => c.id !== "self"));
const target = ref("self");
const options = computed(() => [{ label: "Auto-amélioration (Guildery)", value: "self" }, ...prod.value.map((c) => ({ label: c.label, value: c.id }))]);
const targetLabel = computed(() => options.value.find((o) => o.value === target.value)?.label ?? "");
// À l'ouverture : le contexte actif s'il est de production, sinon l'unique contexte de production quand on est sur le board de production, sinon Self.
watch(newTask, (open) => {
  if (!open) return;
  const active = prod.value.find((c) => c.id === context.value);
  const only = route.path.startsWith("/board/production") && prod.value.length === 1 ? prod.value[0] : undefined;
  target.value = (active ?? only)?.id ?? "self";
});
// Optimiste : la fenêtre se ferme et le texte part au geste, avec une confirmation immédiate (seul le numéro de la carte attend le cœur, `Ouvrir` le porte
// quand il arrive). Refusée, la fenêtre rouvre avec le texte et la raison, et la confirmation cède la place à l'erreur.
async function submit() {
  const description = text.value;
  if (!description.trim() || sending.value) return;
  sending.value = true;
  failure.value = "";
  const where = target.value === "self" ? "" : ` · ${targetLabel.value}`;
  const pendingId = `new-task-${Date.now()}`;
  toast.add({ id: pendingId, title: "Tâche envoyée", description: `Une session de cadrage démarre${where}.`, icon: "i-lucide-check", color: "success", duration: 0 });
  text.value = ""; newTask.value = false;
  const receipt = await addProblem(description, target.value);
  sending.value = false;
  toast.remove(pendingId);
  if (!receipt.ok) {
    if (!text.value) text.value = description;
    failure.value = receipt.error.message; newTask.value = true;
    toast.add({ title: "Tâche non créée", description: receipt.error.message, icon: "i-lucide-circle-alert", color: "error" });
    return;
  }
  toast.add({ title: `Tâche ${receipt.task} créée`, description: `Une session de cadrage démarre${where}.`, icon: "i-lucide-check", color: "success", actions: [{ label: "Ouvrir", to: `/board/tasks/${receipt.task}` }] });
}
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
