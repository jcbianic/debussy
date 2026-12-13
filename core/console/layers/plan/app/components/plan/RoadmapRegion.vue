<script setup lang="ts">
// The region of the page Planification that draws the road: the plan at a cut (grouped by feature or board through links that rewrite the address), its horizons in columns, and the placing of an intake or a feature in
// one of them, and opens the arming of a ready intake (the intake's region). It acts through usePlanRoadmap and binds no key; the page awaits the first read (the region does not). Nothing here makes a card.
import type { PlanCut } from "../../utils/planAddress";

const props = defineProps<{ cut: PlanCut }>();
const { t } = useI18n();
const road = usePlanRoadmap(() => props.cut);
const { columns, rows, releases, problem, empty, busy, failure } = road;
const tongue = useTongue();
const cuts = computed(() => planRows(tongue.value, props.cut));
const axes = computed(() => planColumns(tongue.value, props.cut));
const arming = ref("");   // the ready intake whose arming is open: its region reads the board's load when it opens, not before
</script>

<template>
  <section class="plan-road" data-test="plan-road" :aria-busy="busy">
    <BaseNotice v-if="road.error.value && !columns.length" tone="bad" icon="i-lucide-unplug">{{ t("plan.road.gatewayDown") }}</BaseNotice>
    <template v-else>
      <BaseNotice v-if="problem" tone="warn" icon="i-lucide-file-warning" data-test="plan-road-problem">{{ t("plan.road.problem", { why: problem }) }}</BaseNotice>
      <p class="plan-road__hint">{{ empty ? t("plan.road.empty") : t("plan.road.hint") }}</p>
      <nav class="plan-cuts" :aria-label="t('plan.road.group')" data-test="plan-cuts">
        <NuxtLink v-for="c in cuts" :key="c.id" :to="c.to" class="plan-cut" :aria-current="c.active ? 'true' : undefined" data-test="plan-cut">{{ c.label }}</NuxtLink>
      </nav>
      <nav class="plan-cuts" :aria-label="t('plan.road.columnsLabel')" data-test="plan-axes">
        <NuxtLink v-for="a in axes" :key="a.id" :to="a.to" class="plan-cut" :aria-current="a.active ? 'true' : undefined" data-test="plan-axis">{{ a.label }}</NuxtLink>
      </nav>
      <PlanReleaseRegion v-if="cut.columns === 'release'" :boards="cut.boards" />
      <PlanGrid :columns="columns" :rows="rows" :by="cut.rows" :axis="cut.columns" :releases="releases" @place="road.place" @file="road.file" @arm="arming = $event" />
      <PlanIntakeRegion v-if="arming" :intake-key="arming" @close="arming = ''; void road.refresh()" />
    </template>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="plan-failure">{{ failure }}</BaseNotice>
  </section>
</template>
