<script setup lang="ts">
// the load is read here and only here, never polled
const props = defineProps<{ intakeKey: string; title?: string }>();
const emit = defineEmits<{ close: [] }>();
const intake = usePlanIntake();
const { plan } = usePlanRead();
const title = computed(() => props.title ?? planIntakes((plan.value?.columns ?? []).flatMap((c) => c.tiles)).find((i) => i.key === props.intakeKey)?.title ?? "");
const open = computed({ get: () => intake.arming.value !== "", set: (shown: boolean) => { if (!shown) intake.cancel(); } });
void intake.open(props.intakeKey).then((opened) => { if (!opened) emit("close"); });
watch(() => intake.arming.value, (key) => { if (key === "") emit("close"); });
const confirm = () => void intake.confirm();
</script>

<template>
  <PlanArm v-if="intake.load.value" v-model:open="open" :title="title" :load="intake.load.value" :busy="intake.busy.value" :failure="intake.failure.value" @confirm="confirm" />
</template>
