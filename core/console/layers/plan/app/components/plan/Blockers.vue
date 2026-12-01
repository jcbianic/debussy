<script setup lang="ts">
// What an intake waits for: each blocker by its title, finished ones struck (they hold nothing), a failed one saying so (it holds still).
// With `candidates` the Director may add or remove one: the component emits the whole set that results, never a key it shows. Presenter.
import type { PlanBlocker } from "../../utils/plan";

const props = defineProps<{ blockers: readonly PlanBlocker[]; candidates?: readonly { key: string; title: string }[] }>();
const emit = defineEmits<{ change: [keys: string[]] }>();
const { t } = useI18n();
const keys = computed(() => props.blockers.map((b) => b.key));
const offered = computed(() => (props.candidates ?? []).filter((c) => !keys.value.includes(c.key)));
const add = (e: Event) => { const key = (e.target as HTMLSelectElement).value; if (key) emit("change", [...keys.value, key]); };
const remove = (key: string) => emit("change", keys.value.filter((k) => k !== key));
</script>

<template>
  <ul v-if="blockers.length || candidates" class="plan-blockers" data-test="plan-blockers">
    <li v-for="b in blockers" :key="b.key" class="plan-blocker" :data-holds="b.holds" :data-phase="b.phase" data-test="plan-blocker">
      <UIcon name="i-lucide-lock" />
      <span>{{ t("plan.blockers.by", { title: b.title }) }}</span>
      <span v-if="b.phase === 'failed'" class="plan-blocker__failed" data-test="plan-blocker-failed">{{ t("plan.blockers.failed") }}</span>
      <UButton v-if="candidates" size="xs" color="neutral" variant="ghost" icon="i-lucide-x" :aria-label="t('plan.blockers.remove', { title: b.title })" data-test="plan-blocker-remove" @click="remove(b.key)" />
    </li>
    <li v-if="candidates && offered.length">
      <select class="plan-select" :aria-label="t('plan.blockers.add')" data-test="plan-blocker-add" @change="add">
        <option value="">{{ t("plan.blockers.add") }}</option>
        <option v-for="c in offered" :key="c.key" :value="c.key">{{ c.title }}</option>
      </select>
    </li>
  </ul>
</template>
