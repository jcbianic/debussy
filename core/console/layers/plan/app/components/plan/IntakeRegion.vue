<script setup lang="ts">
// The region of the page Planification that arms: opened on a ready intake (its key), it reads the load of the intake's board once, shows it
// in a confirmation, arms through usePlanIntake and asks to be closed. It binds no key. The load is read here and only here: never polled.
const props = defineProps<{ intakeKey: string }>();
const emit = defineEmits<{ close: [] }>();
const intake = usePlanIntake();
const { plan } = usePlanRead();
const title = computed(() => (plan.value?.columns ?? []).flatMap((c) => c.tiles).find((t) => t.intake.key === props.intakeKey)?.intake.title ?? "");
const open = computed({ get: () => intake.arming.value !== "", set: (shown: boolean) => { if (!shown) intake.cancel(); } });
void intake.open(props.intakeKey).then((opened) => { if (!opened) emit("close"); });
watch(() => intake.arming.value, (key) => { if (key === "") emit("close"); });
const confirm = () => void intake.confirm();
</script>

<template>
  <PlanArm v-if="intake.load.value" v-model:open="open" :title="title" :load="intake.load.value" :busy="intake.busy.value" :failure="intake.failure.value" @confirm="confirm" />
</template>
