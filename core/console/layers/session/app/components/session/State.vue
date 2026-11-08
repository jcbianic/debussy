<script setup lang="ts">
// Le rail de la liste quand aucune session n'est choisie : l'état des sessions. Combien (non archivées) dans chaque statut, du plus pressant
// au plus calme — cliquer un statut filtre la table, le recliquer la rend entière —, la capacité de la passerelle, ce que les runs ont coûté.
import type { Capacity, StatusFilter, Summary } from "../../utils/sessions";

const props = defineProps<{ summary: Summary; capacity: Capacity; status: StatusFilter }>();
const emit = defineEmits<{ filter: [status: StatusFilter] }>();
const present = computed(() => STATUSES.filter((st) => props.summary.statuses[st]));
const count = computed(() => present.value.reduce((n, st) => n + (props.summary.statuses[st] ?? 0), 0));
const spent = computed(() => [{ label: "24 h", value: usd(props.summary.spent_day) }, { label: "7 jours", value: usd(props.summary.spent_week) }]);
</script>

<template>
  <BaseFold title="État des sessions" :count="count">
    <ul v-if="present.length" class="sess-state" data-test="state">
      <li v-for="st in present" :key="st">
        <button type="button" :aria-pressed="status === st" @click="emit('filter', status === st ? 'all' : st)">
          <SessionStatus :status="st" /><b class="num">{{ summary.statuses[st] }}</b>
        </button>
      </li>
    </ul>
    <p v-else class="sess-state__none">Rien à compter pour l'instant.</p>
  </BaseFold>
  <BaseFold title="Capacité"><SessionCapacity :capacity="capacity" /></BaseFold>
  <BaseFold title="Coût des runs"><BaseTiles :tiles="spent" data-test="spent" /></BaseFold>
</template>
