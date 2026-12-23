<script setup lang="ts">
import type { Roster } from "../../utils/roster";
const { usd } = useFormat();

const props = defineProps<{ roster: Roster }>();
defineEmits<{ talk: [agent: string]; sort: [key: string] }>();
const { t } = useI18n();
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
            <th :colspan="roster.places.length + 1" scope="rowgroup">
              <b>{{ g.department || t("agent.roster.noDepartment") }}</b>
              <span>{{ t("agent.roster.agents", { n: g.rows.length }) }}</span>
            </th>
            <td class="num" data-test="agents-department-cost">{{ usd(g.cost) }}</td>
          </tr>
          <tr v-for="r in g.rows" :key="r.agent.id" data-test="agent-row">
            <td>
              <AgentBadge :agent="r.agent" :role="false" @talk="$emit('talk', $event)" />
              <span v-if="r.line" class="agent-title" :title="r.hint || undefined" data-test="agent-line">{{ r.line }}</span>
              <span v-if="r.free" :class="r.free === 'idle' ? 'roster__flag' : 'agent-title'" data-test="agent-free">{{ r.free === "idle" ? t("agent.roster.idle") : t("agent.roster.delegated") }}</span>
              <span v-if="r.missing" class="roster__flag" data-test="agent-skills-missing">{{ t("agent.roster.skillsMissing", { n: r.missing }) }}</span>
              <span v-if="r.sameName.length" class="roster__flag" data-test="agent-same-name">{{ t("agent.roster.sameName", { n: r.sameName.length }, r.sameName.length) }}</span>
            </td>
            <td v-for="(c, i) in r.cells" :key="roster.places[i]!.scope" :data-lit="roster.places[i]!.scope === roster.place || undefined">
              <span v-if="c && 'post' in c" class="roster__post" :title="c.post">{{ c.post }}</span>
              <span v-else-if="c" class="roster__team">{{ t("agent.roster.team") }}</span>
            </td>
            <td class="num">{{ usd(r.agent.cost_usd) }}</td>
          </tr>
        </tbody>
        <tfoot>
          <tr class="roster__department" data-test="agents-total">
            <th :colspan="roster.places.length + 1" scope="row"><b>{{ t("agent.roster.whole") }}</b></th>
            <td class="num">{{ usd(roster.cost) }}</td>
          </tr>
        </tfoot>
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
