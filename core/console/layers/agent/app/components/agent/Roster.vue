<script setup lang="ts">
// The Agents page's one view (ADR 0091): a warning when an agent file does not read, the team as a table (a row per agent under its department;
// its badge with « Converser », and under it its title or « model · effort », « Sur aucun lieu », a same name; a column per place, the post or
// « Équipe »; the cost last; the headers sort, ADR 0091), then, folded, the registry's entries that have neither file nor post. A presenter: the page computes the roster.
import type { Roster } from "../../utils/roster";

const props = defineProps<{ roster: Roster }>();
defineEmits<{ talk: [agent: string]; sort: [key: string] }>();
const { t } = useI18n();
// The headers: the agent, a column per place, the cost; `key` is the sort's (the place's scope for a place).
const heads = computed(() => [
  { key: "agent", label: t("agent.col.agent"), lit: false, num: false },
  ...props.roster.places.map((p) => ({ key: p.scope, label: p.name, lit: p.scope === props.roster.place, num: false })),
  { key: "cost", label: t("agent.roster.cost"), lit: false, num: true },
]);
const ariaSort = (key: string) => (props.roster.sort.key !== key ? "none" : props.roster.sort.asc ? "ascending" : "descending");
</script>

<template>
  <div class="roster">
    <BaseNotice v-if="roster.unreadable.length" tone="bad" icon="i-lucide-triangle-alert" data-test="agents-unreadable">
      <span>
        <b>{{ t("agent.roster.unreadable") }}</b>
        <span v-for="u in roster.unreadable" :key="u.id" class="roster__file">
          <NuxtLink :to="agentPath(u.id)" class="agent-link">{{ u.shown }}</NuxtLink> · <code>{{ u.file }}</code> : {{ u.error }}
        </span>
      </span>
    </BaseNotice>

    <div class="table-wrap">
      <table class="table roster__table" data-test="agents">
        <thead>
          <tr>
            <th v-for="h in heads" :key="h.key" scope="col" :class="{ num: h.num }" :data-lit="h.lit || undefined" :aria-sort="ariaSort(h.key)">
              <button type="button" class="table__sort" @click="$emit('sort', h.key)">
                {{ h.label }}<UIcon v-if="roster.sort.key === h.key" :name="roster.sort.asc ? 'i-lucide-arrow-up' : 'i-lucide-arrow-down'" class="icon-s" />
              </button>
            </th>
          </tr>
        </thead>
        <tbody v-for="g in roster.groups" :key="g.department">
          <tr class="roster__department" data-test="agents-department">
            <th :colspan="roster.places.length + 2" scope="rowgroup">
              <b>{{ g.department || t("agent.roster.noDepartment") }}</b>
              <span>{{ t("agent.roster.agents", { n: g.rows.length }) }}</span>
              <span class="num">{{ usd(g.cost) }}</span>
            </th>
          </tr>
          <tr v-for="r in g.rows" :key="r.agent.id" data-test="agent-row">
            <td>
              <AgentBadge :agent="r.agent" :role="false" @talk="$emit('talk', $event)" />
              <span v-if="r.line" class="agent-title" :title="r.hint || undefined" data-test="agent-line">{{ r.line }}</span>
              <span v-if="r.noPlace" class="roster__flag" data-test="agent-no-place">{{ t("agent.roster.noPlace") }}</span>
              <span v-if="r.sameName.length" class="roster__flag" data-test="agent-same-name">{{ t("agent.roster.sameName", { n: r.sameName.length }, r.sameName.length) }}</span>
            </td>
            <td v-for="(c, i) in r.cells" :key="roster.places[i]!.scope" :data-lit="roster.places[i]!.scope === roster.place || undefined">
              <template v-if="c && 'post' in c">{{ c.post }}</template>
              <span v-else-if="c" class="roster__team">{{ t("agent.roster.team") }}</span>
            </td>
            <td class="num">{{ usd(r.agent.cost_usd) }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <BaseDisclosure v-if="roster.registry.entries.length" :label="t('agent.roster.registry', { n: roster.registry.entries.length })"
                    :hint="t('agent.roster.registryHint', { cost: usd(roster.registry.cost) })" data-test="agents-registry">
      <p class="roster__note">{{ t("agent.roster.registryNote") }}</p>
      <ul class="roster__ghosts">
        <li v-for="e in roster.registry.entries" :key="e.id">
          <NuxtLink :to="agentPath(e.id)" class="agent-link">{{ e.shown }}</NuxtLink>
          <span class="num">{{ t("agent.roster.registryLine", { n: e.assignments, cost: usd(e.cost) }) }}</span>
        </li>
      </ul>
    </BaseDisclosure>
  </div>
</template>
