<script setup lang="ts">
const props = defineProps<{ featureKey: string }>();
const { t } = useI18n();
const view = usePlanFeature(() => props.featureKey);
const { copy } = useNotify();
const { feature, intakes, looks, missing } = view;
const armable = (key: string) => feature.value?.frontier?.includes(key) ?? false;   // what the plan says arms now, never recomputed here
const candidates = computed(() => intakes.value.filter((i) => i.card === null && !i.progress).map((i) => ({ key: i.key, title: i.title })));
const arming = ref("");
const road = `${planPath()}?vue=route`;
</script>

<template>
  <section class="plan-featureview" data-test="plan-featureview">
    <div v-if="missing" class="plan-empty" data-test="plan-feature-missing">
      <h2>{{ t("plan.feature.missing") }}</h2>
      <UButton color="neutral" variant="outline" icon="i-lucide-arrow-left" :to="road" :label="t('plan.feature.back')" data-test="plan-feature-back" />
    </div>
    <BaseNotice v-else-if="view.error.value && !feature" tone="bad" icon="i-lucide-unplug">{{ t("plan.road.gatewayDown") }}</BaseNotice>
    <template v-else-if="feature">
      <p class="plan-featureview__destination" data-test="plan-feature-destination"><b>{{ t("plan.feature.destination") }}</b> {{ feature.destination }}</p>
      <h2 class="plan-list__group">{{ t("plan.feature.intakes") }}<span>{{ intakes.length }}</span></h2>
      <p v-if="!intakes.length" class="plan-road__hint" data-test="plan-feature-none">{{ t("plan.feature.none") }}</p>
      <div class="plan-featureview__intakes">
        <PlanTile v-for="i in intakes" :key="i.key" :intake="i" :horizons="[]" :horizon="i.horizon" :looks="looks" :armable="armable(i.key)" :candidates="candidates.filter((c) => c.key !== i.key)" @arm="arming = $event" @copy="copy" @block="(key: string, by: string[]) => void view.block(key, by)" />
      </div>
      <PlanIntakeRegion v-if="arming" :intake-key="arming" :title="intakes.find((i) => i.key === arming)?.title" @close="arming = ''; void view.refresh()" />
    </template>
  </section>
</template>
