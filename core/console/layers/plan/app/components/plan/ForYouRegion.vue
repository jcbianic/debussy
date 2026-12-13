<script setup lang="ts">
// The region of the page Planification that lists what is addressed to the Director who reads and may be armed now: each row names the intake,
// its feature and board, its finished blockers with the handoff version each left, and offers « Armer », which opens the arming (the intake's
// region). The rows are the brick's (`PlanView.yours`): nothing is filtered here. It acts through usePlanForYou and binds no key.
const { t } = useI18n();
const props = withDefaults(defineProps<{ cut?: PlanCut }>(), { cut: () => PLAN_PLAIN_CUT });
const { rows, refresh } = usePlanForYou(() => props.cut);
const arming = ref("");   // the intake whose arming is open: its region reads the board's load when it opens
const title = computed(() => rows.value.find((r) => r.intake.key === arming.value)?.intake.title);
</script>

<template>
  <section class="plan-foryou" :data-empty="rows.length === 0 ? '' : undefined" data-test="plan-foryou" aria-labelledby="plan-foryou-title">
    <div class="plan-foryou__head">
      <h2 id="plan-foryou-title"><UIcon name="i-lucide-inbox" />{{ t("plan.foryou.title") }}</h2>
      <span class="plan-foryou__n" data-test="plan-foryou-count">{{ rows.length }}</span>
      <p class="plan-foryou__hint">{{ rows.length ? t("plan.foryou.hint") : t("plan.foryou.empty") }}</p>
    </div>
    <ol v-if="rows.length" class="plan-foryou__rows">
      <li v-for="r in rows" :key="r.intake.key" class="plan-foryou__row" data-test="plan-foryou-row">
        <div class="plan-foryou__what">
          <b>{{ r.intake.title }}</b>
          <span><span v-if="r.feature">{{ r.feature }}</span><span v-if="r.intake.board">{{ r.intake.board }}</span></span>
        </div>
        <ul class="plan-foryou__from">
          <li v-for="b in r.blockers" :key="b.key" class="plan-foryou__blocker">
            <UIcon name="i-lucide-check" /><span>{{ b.title }}</span>
            <span v-if="b.handoff" class="plan-foryou__chip" data-test="plan-foryou-handoff"><UIcon name="i-lucide-package" />{{ t("plan.foryou.handoff", { version: b.handoff }) }}</span>
          </li>
        </ul>
        <UButton size="xs" icon="i-lucide-play" :label="t('plan.arm.action')" data-test="plan-foryou-arm" @click="arming = r.intake.key" />
      </li>
    </ol>
    <PlanIntakeRegion v-if="arming" :intake-key="arming" :title="title" @close="arming = ''; void refresh()" />
  </section>
</template>
