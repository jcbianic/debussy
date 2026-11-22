<script setup lang="ts">
// The list's rail when no session is chosen: the state of the sessions. How many (not archived) in each status, from the most pressing to the
// calmest — clicking a status filters the table, clicking it again makes it whole —, the gateway's capacity, what the runs cost.
import type { Capacity, StatusFilter, Summary } from "../../utils/sessions";

const props = defineProps<{ summary: Summary; capacity: Capacity; status: StatusFilter }>();
const emit = defineEmits<{ filter: [status: StatusFilter] }>();
const present = computed(() => STATUSES.filter((st) => props.summary.statuses[st]));
const count = computed(() => present.value.reduce((n, st) => n + (props.summary.statuses[st] ?? 0), 0));
const { t } = useI18n();
const spent = computed(() => [{ label: t("session.state.day"), value: usd(props.summary.spent_day) }, { label: t("session.state.week"), value: usd(props.summary.spent_week) }]);
</script>

<template>
  <BaseFold name="session-state-activity" :title="t('session.state.title')" icon="i-lucide-activity" :count="count">
    <ul v-if="present.length" class="sess-state" data-test="state">
      <li v-for="st in present" :key="st">
        <button type="button" :aria-pressed="status === st" @click="emit('filter', status === st ? 'all' : st)">
          <SessionStatus :status="st" /><b class="num">{{ summary.statuses[st] }}</b>
        </button>
      </li>
    </ul>
    <p v-else class="sess-state__none">{{ t('session.state.none') }}</p>
  </BaseFold>
  <BaseFold name="session-state-capacity" :title="t('session.state.capacity')" icon="i-lucide-gauge"><SessionCapacity :capacity="capacity" /></BaseFold>
  <BaseFold name="session-state-cost" :title="t('session.state.cost')" icon="i-lucide-coins"><BaseTiles :tiles="spent" data-test="spent" /></BaseFold>
</template>
