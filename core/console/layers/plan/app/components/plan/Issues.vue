<script setup lang="ts">
import type { PlanIssue } from "../../utils/plan";

defineProps<{ issues: PlanIssue[] | undefined; failure: string; busy: boolean }>();   // undefined: not read yet
defineEmits<{ take: [issue: PlanIssue]; reread: [] }>();
const { t } = useI18n();
</script>

<template>
  <section class="plan-issues" :aria-label="t('plan.issues.label')" data-test="plan-issues">
    <h3 class="plan-list__group">
      <UIcon name="i-lucide-circle-dot" />{{ t("plan.issues.title") }}<span v-if="issues?.length || !failure">{{ issues ? issues.length : "…" }}</span>
      <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-refresh-cw" :label="t('plan.issues.reread')" :disabled="busy" data-test="plan-issues-reread" @click="$emit('reread')" />
    </h3>
    <BaseNotice v-if="failure" tone="warn" icon="i-lucide-unplug" data-test="plan-issues-failure">{{ t("plan.issues.failure", { why: failure }) }}</BaseNotice>
    <ul class="plan-issues__list">
      <li v-for="i in issues" :key="i.source" class="plan-issue" data-test="plan-issue">
        <span class="plan-issue__title">{{ i.title }}</span>
        <span class="plan-issue__ref">#{{ i.number }} · {{ i.board_name }}</span>
        <UButton size="xs" color="neutral" variant="outline" :label="t('plan.issues.take')" :disabled="busy" data-test="plan-issue-take" @click="$emit('take', i)" />
      </li>
    </ul>
  </section>
</template>
