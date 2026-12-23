<script setup lang="ts">
import type { PlanCut } from "../../utils/planAddress";

const props = defineProps<{ cut: PlanCut }>();
const { t } = useI18n();
const road = usePlanRoadmap(() => props.cut);
const { copy } = useNotify();
const { shown, stale, columns, rows, releases, looks, problem, empty, busy, failure } = road;
const tongue = useTongue();
const cuts = computed(() => planRows(tongue.value, props.cut));
const axes = computed(() => planColumns(tongue.value, props.cut));
const arming = ref("");
</script>

<template>
  <section class="plan-road" data-test="plan-road" :aria-busy="busy">
    <BaseNotice v-if="road.error.value && !columns.length" tone="bad" icon="i-lucide-unplug">{{ t("plan.road.gatewayDown") }}</BaseNotice>
    <template v-else>
      <BaseNotice v-if="problem" tone="warn" icon="i-lucide-file-warning" data-test="plan-road-problem">{{ t("plan.road.problem", { why: problem }) }}</BaseNotice>
      <p class="plan-road__hint" data-test="plan-road-hint">{{ empty ? t("plan.road.empty") : shown.columns === "release" ? t("plan.road.hintRelease") : t("plan.road.hint") }}</p>
      <nav class="plan-cuts" aria-labelledby="plan-cuts-label" data-test="plan-cuts">
        <span id="plan-cuts-label" class="plan-cuts__label">{{ t("plan.road.group") }}</span>
        <NuxtLink v-for="c in cuts" :key="c.id" :to="c.to" class="plan-cut" :aria-current="c.active ? 'true' : undefined" data-test="plan-cut">{{ c.label }}</NuxtLink>
      </nav>
      <nav class="plan-cuts" aria-labelledby="plan-axes-label" data-test="plan-axes">
        <span id="plan-axes-label" class="plan-cuts__label">{{ t("plan.road.columnsLabel") }}</span>
        <NuxtLink v-for="a in axes" :key="a.id" :to="a.to" class="plan-cut" :aria-current="a.active ? 'true' : undefined" data-test="plan-axis">{{ a.label }}</NuxtLink>
      </nav>
      <PlanReleaseRegion v-if="shown.columns === 'release'" :boards="cut.boards" />
      <PlanGrid :aria-busy="stale" :columns="columns" :rows="rows" :by="shown.rows" :axis="shown.columns" :releases="releases" :looks="looks" @copy="copy" @place="road.place" @file="road.file" @arm="arming = $event" />
      <PlanIntakeRegion v-if="arming" :intake-key="arming" @close="arming = ''; void road.refresh()" />
    </template>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="plan-failure">{{ failure }}</BaseNotice>
  </section>
</template>
