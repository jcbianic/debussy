<script setup lang="ts">
// The region of the page Planification that sorts: the intakes still raw in a list, the one in front with the form that decides it, and what
// the page is when there is none (a first use, or everything sorted). It acts through usePlanTriage and binds no key: the page binds them
// (planCommands) on the same state, and awaits the first read (the region does not: it draws what the page has read). `capturing` (v-model) opens the form of an idea, which the page's button and its key `n` also open.

const capturing = defineModel<boolean>("capturing", { required: true });
const props = withDefaults(defineProps<{ cut?: PlanCut }>(), { cut: () => PLAN_PLAIN_CUT });
const { t } = useI18n();
const tongue = useTongue();
const now = useNow();
const triage = usePlanTriage(() => props.cut);
const { intakes, issues, issuesFailure, current, first, boards, targets, features, feature, addressees, addressee, form, dropping, merging, motive, busy, failure } = triage;
const limited = computed(() => props.cut.boards.length > 0);   // the plan puts the intakes of the boards first, then those without one: the title says where they begin
const roadTo = computed(() => `${planPath()}?${new URLSearchParams({ vue: "route", ...planCutQuery(planTriageCut(props.cut)) })}`);
const noted = async (idea: { title: string; brief: string }) => { if (await triage.capture(idea)) capturing.value = false; };
</script>

<template>
  <section class="plan-triage" data-test="plan-triage">
    <PlanIssues :issues="issues" :failure="issuesFailure" :busy="busy" @take="triage.take" @reread="triage.reread" />
    <BaseNotice v-if="triage.error.value && !intakes.length && first" tone="bad" icon="i-lucide-unplug">{{ t("plan.gatewayDown") }}</BaseNotice>
    <div v-else-if="!current" class="plan-empty" :data-test="first ? 'plan-empty-first' : 'plan-empty-done'">
      <span class="plan-empty__glyph"><UIcon :name="first ? 'i-lucide-list-checks' : 'i-lucide-check'" /></span>
      <h2>{{ first ? t("plan.empty.firstTitle") : t("plan.empty.doneTitle") }}</h2>
      <p>{{ first ? t("plan.empty.firstText") : t("plan.empty.doneText") }}</p>
      <div class="plan-empty__actions">
        <UButton v-if="first" icon="i-lucide-plus" :label="t('plan.capture.action')" data-test="plan-empty-capture" @click="capturing = true" />
        <UButton v-else color="neutral" variant="outline" trailing-icon="i-lucide-arrow-right" :to="roadTo" :label="t('plan.empty.road')" data-test="plan-empty-road" />
      </div>
    </div>
    <div v-else class="plan-triage__layout">
      <div class="plan-list" role="listbox" :aria-label="t('plan.list.label')">
        <h3 class="plan-list__group"><UIcon name="i-lucide-lightbulb" />{{ t("plan.list.ideas") }}<span>{{ intakes.length }}</span></h3>
        <template v-for="(i, at) in intakes" :key="i.key">
          <h3 v-if="limited && !i.board && !(at && !intakes[at - 1]!.board)" class="plan-list__group plan-list__group--without" data-test="plan-without-board"><UIcon name="i-lucide-circle-dashed" />{{ t("plan.scope.without") }}</h3>
          <PlanIntake :intake="i" :current="i.key === current.key" :now="now" @open="triage.open" />
        </template>
      </div>
      <div class="plan-focus" data-test="plan-focus">
        <div class="plan-focus__source">
          <UIcon name="i-lucide-lightbulb" />
          <b>{{ t("plan.intake.idea") }}</b>
          <span>{{ t("plan.intake.by", { who: current.created_by_name }) }} · {{ ago(current.created_at, now, tongue) }}</span>
          <span v-if="planTriageWord(current.triage)" class="plan-badge" :data-triage="current.triage">{{ tongue.label(planTriageWord(current.triage)!) }}</span>
        </div>
        <h2 class="plan-focus__title">{{ current.title }}</h2>
        <p v-if="current.brief" class="plan-focus__brief">{{ current.brief }}</p>
        <PlanMerge v-if="merging" :targets="targets" :busy="busy" @merge="triage.merge" @cancel="merging = false" />
        <PlanDrop v-else-if="dropping" v-model:motive="motive" :busy="busy" @submit="triage.drop" @cancel="dropping = false" />
        <PlanDecide v-else v-model:form="form" v-model:feature="feature" v-model:addressee="addressee" :addressees="addressees" :boards="boards" :features="features" :busy="busy" @rank="triage.rank" @clarify="triage.clarify" @merge="merging = true" @drop="dropping = true" />
        <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="plan-failure">{{ failure }}</BaseNotice>
        <p class="plan-focus__keys" :aria-label="t('plan.keys.label')">
          <span><UKbd value="J" /> <UKbd value="K" /> {{ t("plan.keys.move") }}</span>
          <span><UKbd value="R" /> {{ t("plan.keys.rank") }}</span>
          <span><UKbd value="P" /> {{ t("plan.keys.clarify") }}</span>
          <span><UKbd value="M" /> {{ t("plan.keys.merge") }}</span>
          <span><UKbd value="X" /> {{ t("plan.keys.drop") }}</span>
          <span><UKbd value="Z" /> {{ t("plan.keys.undo") }}</span>
          <span><UKbd value="N" /> {{ t("plan.keys.capture") }}</span>
        </p>
      </div>
    </div>
    <PlanCapture v-model:open="capturing" :busy="busy" :failure="failure" @submit="noted" />
  </section>
</template>
