<script setup lang="ts">
const props = defineProps<{ task: string; orchestrated?: boolean; size?: "xs" | "sm" | "lg" }>();
const { retry, gw } = useConsole();
const toast = useToast();
const busy = ref(false);

// Le cœur relance la livraison ou le cadrage ; la carte repart quand le snapshot suivant arrive.
async function relancer() {
  busy.value = true;
  const receipt = await retry(props.task);
  busy.value = false;
  if (!receipt.ok) { toast.add({ title: "Relance refusée", description: receipt.error.message, color: "error", icon: "i-lucide-circle-alert" }); return; }
  toast.add({ title: "Carte relancée", description: props.orchestrated ? L.card.exchanges.resumeWhy : props.task, color: "success", icon: "i-lucide-rotate-cw" });
}
</script>

<template>
  <UButton v-if="gw.can('retry')" label="Relancer" icon="i-lucide-rotate-cw" :size="size ?? 'sm'" :loading="busy" :aria-label="`Relancer ${task}`" @click.stop.prevent="relancer" />
</template>
