<script setup lang="ts">
// The list's rail when no session is chosen: the state of the sessions. How many (not archived) in each status, from the most pressing to the
// calmest — clicking a status filters the table, clicking it again makes it whole —, the gateway's capacity, what the runs cost.
import type { Capacity, StatusFilter, Summary } from "../../utils/sessions";

const props = defineProps<{ summary: Summary; capacity: Capacity; status: StatusFilter }>();
const emit = defineEmits<{ filter: [status: StatusFilter] }>();
const present = computed(() => STATUSES.filter((st) => props.summary.statuses[st]));
const count = computed(() => present.value.reduce((n, st) => n + (props.summary.statuses[st] ?? 0), 0));
const spent = computed(() => [{ label: "24 h", value: usd(props.summary.spent_day) }, { label: "7 jours", value: usd(props.summary.spent_week) }]);
</script>

<template>
  <BaseFold title="État des sessions" icon="i-lucide-activity" :count="count">
    <ul v-if="present.length" class="sess-state" data-test="state">
      <li v-for="st in present" :key="st">
        <button type="button" :aria-pressed="status === st" @click="emit('filter', status === st ? 'all' : st)">
          <SessionStatus :status="st" /><b class="num">{{ summary.statuses[st] }}</b>
        </button>
      </li>
    </ul>
    <p v-else class="sess-state__none">Rien à compter pour l'instant.</p>
  </BaseFold>
  <BaseFold title="Capacité" icon="i-lucide-gauge"><SessionCapacity :capacity="capacity" /></BaseFold>
  <BaseFold title="Coût des runs" icon="i-lucide-coins"><BaseTiles :tiles="spent" data-test="spent" /></BaseFold>
</template>
