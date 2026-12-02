<script setup lang="ts">
// The issues the boards' groups offer, apart from the ideas: each with the board it comes from and a button that takes it into the plan
// (a raw intake, then sorted like an idea), and the button that reads GitHub again. When GitHub does not answer, a banner says why. Presenter.
import type { PlanIssue } from "../../utils/plan";

defineProps<{ issues: PlanIssue[]; failure: string; busy: boolean }>();
defineEmits<{ take: [issue: PlanIssue]; reread: [] }>();
const { t } = useI18n();
</script>

<template>
  <section class="plan-issues" :aria-label="t('plan.issues.label')" data-test="plan-issues">
    <h3 class="plan-list__group">
      <UIcon name="i-lucide-circle-dot" />{{ t("plan.issues.title") }}<span>{{ issues.length }}</span>
      <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-refresh-cw" :label="t('plan.issues.reread')" :disabled="busy" data-test="plan-issues-reread" @click="$emit('reread')" />
    </h3>
    <BaseNotice v-if="failure" tone="warn" icon="i-lucide-unplug" data-test="plan-issues-failure">{{ t("plan.issues.failure", { why: failure }) }}</BaseNotice>
    <ul class="plan-issues__list">
      <li v-for="i in issues" :key="i.source" class="plan-issue" data-test="plan-issue">
        <span class="plan-issue__title">{{ i.title }}</span>
        <span class="plan-issue__ref">#{{ i.number }} · {{ i.board }}</span>
        <UButton size="xs" color="neutral" variant="outline" :label="t('plan.issues.take')" :disabled="busy" data-test="plan-issue-take" @click="$emit('take', i)" />
      </li>
    </ul>
  </section>
</template>
