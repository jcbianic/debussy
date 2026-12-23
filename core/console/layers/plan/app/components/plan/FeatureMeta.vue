<script setup lang="ts">
import type { PlanFeatureView } from "../../utils/plan";

defineProps<{ feature: PlanFeatureView }>();
const { t } = useI18n();
const tongue = useTongue();
</script>

<template>
  <BaseMeta data-test="plan-feature-meta">
    <PlanFeatureProgress :progress="feature.progress" />
    <span>{{ feature.horizon ? t("plan.feature.horizon", { horizon: planHorizonWord(tongue, feature.horizon) }) : t("plan.road.none") }}</span>
    <span>{{ feature.release ? t("plan.feature.release", { release: feature.release_name ?? "" }) : t("plan.road.noRelease") }}</span>
  </BaseMeta>
</template>
