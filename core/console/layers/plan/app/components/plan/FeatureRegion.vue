<script setup lang="ts">
// The region of the page of a feature: what it is for (its destination), how far it has come (in intakes) and the intakes it holds, each with its
// card's state; a ready one opens its arming (the intake's region). It acts through usePlanFeature and binds no key. Nothing here makes a card
// but the arming the Director confirms.
const props = defineProps<{ featureKey: string }>();
const { t } = useI18n();
const view = usePlanFeature(() => props.featureKey);
const { feature, intakes, missing } = view;
const arming = ref("");   // the ready intake whose arming is open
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
      <header class="plan-featureview__head">
        <h2 data-test="plan-feature-head">{{ feature.title }}</h2>
        <PlanFeatureProgress :progress="feature.progress" />
      </header>
      <p class="plan-featureview__destination" data-test="plan-feature-destination"><b>{{ t("plan.feature.destination") }}</b> {{ feature.destination }}</p>
      <h3 class="plan-list__group">{{ t("plan.feature.intakes") }}<span>{{ intakes.length }}</span></h3>
      <p v-if="!intakes.length" class="plan-road__hint" data-test="plan-feature-none">{{ t("plan.feature.none") }}</p>
      <div class="plan-featureview__intakes">
        <PlanTile v-for="i in intakes" :key="i.key" :intake="i" :horizons="[]" :horizon="i.horizon" @arm="arming = $event" />
      </div>
      <PlanIntakeRegion v-if="arming" :intake-key="arming" :title="intakes.find((i) => i.key === arming)?.title" @close="arming = ''; void view.refresh()" />
    </template>
  </section>
</template>
