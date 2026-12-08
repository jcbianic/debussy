<script setup lang="ts">
// The confirmation of an arming, in a dialog: the intake's title, then the load of its board (its place, what works, what waits) and what
// follows from it for the card about to be born. The load is shown only here, at the moment of arming. Presenter: it emits `confirm`; the
// region reads the load, arms and closes the dialog.
import type { PlanArming } from "../../utils/plan";

const props = defineProps<{ title: string; load: PlanArming; busy: boolean; failure: string }>();
const open = defineModel<boolean>("open", { required: true });
defineEmits<{ confirm: [] }>();
const { t } = useI18n();
const figures = computed(() => props.load.capacity > 0 ? t("plan.arm.loadLimited", { running: props.load.running, capacity: props.load.capacity, queued: props.load.queued }) : t("plan.arm.loadFree", { running: props.load.running, queued: props.load.queued }));
const runner = computed(() => props.load.runner_name ? t("plan.arm.runner", { runner: props.load.runner_name }) : t("plan.arm.hub"));
const consequence = computed(() => props.load.paused ? t("plan.arm.paused") : props.load.full ? t("plan.arm.full") : t("plan.arm.free"));
</script>

<template>
  <BaseFormDialog v-model:open="open" :title="t('plan.arm.title', { title })" :submit="t('plan.arm.confirm')" :busy="busy" :error="failure" @submit="$emit('confirm')">
    <p class="plan-arm__load" data-test="plan-arm-load"><b>{{ load.board_name }}</b><span>{{ figures }}</span></p>
    <p class="plan-arm__consequence" :data-full="load.full || load.paused" data-test="plan-arm-consequence">{{ consequence }}</p>
    <div v-if="load.addressee" class="plan-arm__who" data-test="plan-arm-addressee">
      <p><b>{{ t("plan.arm.addressee", { name: load.addressee_name || load.addressee }) }}</b><span>{{ runner }}</span></p>
      <p v-if="load.absent" class="plan-arm__consequence" data-full="true" data-test="plan-arm-absent">{{ t("plan.arm.absent", { why: load.absent }) }}</p>
    </div>
    <div v-if="load.received.length" class="plan-arm__received" data-test="plan-arm-received">
      <p>{{ t("plan.arm.received") }}</p>
      <ul><li v-for="b in load.received" :key="b.key">{{ b.handoff ? t("plan.arm.receivedHandoff", { title: b.title, version: b.handoff }) : t("plan.arm.receivedNone", { title: b.title }) }}</li></ul>
    </div>
  </BaseFormDialog>
</template>
