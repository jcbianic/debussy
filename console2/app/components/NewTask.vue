<script setup lang="ts">
// FAB + modale : décrire un problème depuis n'importe quel écran. Le cœur cadre le problème et rend une proposition à trancher.
const { newTask } = useOverlays();
const dock = useChatDock();
const { gw, addProblem } = useConsole();
const toast = useToast();
const onCard = useCardRoute(); // sur une page de carte, le bouton vit dans la sidebar
const text = ref("");
const sending = ref(false);
const failure = ref("");
const canSend = computed(() => gw.can("problem"));
async function submit() {
  if (!text.value.trim() || sending.value) return;
  sending.value = true;
  failure.value = "";
  const receipt = await addProblem(text.value);
  sending.value = false;
  if (!receipt.ok) { failure.value = receipt.error.message; return; }
  toast.add({ title: `Tâche ${receipt.task} créée`, description: "Une session de cadrage démarre.", icon: "i-lucide-check", color: "success", actions: [{ label: "Ouvrir", to: `/board/tasks/${receipt.task}` }] });
  text.value = ""; newTask.value = false;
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
        <UFormField label="Ce qui ne va pas" required><UTextarea v-model="text" :rows="6" autofocus class="w-full" placeholder="Ex. : les revues restent muettes quand le diff est vide" @keydown.meta.enter.prevent="submit" /></UFormField>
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
