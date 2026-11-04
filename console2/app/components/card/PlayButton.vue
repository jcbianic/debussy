<script setup lang="ts">
// « Play » : le Directeur dit que cette carte doit avancer. Le cœur sait quoi faire selon l'étape (ProposalFlow.advance) : une idée que
// personne ne cadre repart chez AIOps, un Go sans session est confié au maestro. Même commande `retry` que « Relancer ».
const props = defineProps<{ task: string; orchestrated?: boolean; size?: "xs" | "sm" }>();
const { retry, gw } = useConsole();
const toast = useToast();
const busy = ref(false);

async function play() {
  busy.value = true;
  const receipt = await retry(props.task);
  busy.value = false;
  if (!receipt.ok) { toast.add({ title: "Rien à relancer", description: receipt.error.message, color: "error", icon: "i-lucide-circle-alert" }); return; }
  toast.add({ title: "Carte relancée", description: props.orchestrated ? L.card.exchanges.resumeWhy : props.task, color: "success", icon: "i-lucide-play" });
}
</script>

<template>
  <UButton v-if="gw.can('retry')" icon="i-lucide-play" :size="size ?? 'xs'" color="neutral" variant="outline" :loading="busy" label="Faire avancer"
           :aria-label="`Faire avancer ${task}`" title="Dire que cette carte doit avancer : le cœur relance ce qui la retient" @click.stop.prevent="play" />
</template>
