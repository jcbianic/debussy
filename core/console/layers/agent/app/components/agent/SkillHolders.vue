<script setup lang="ts">
// The agents a skill is installed on (ADR 0076: agents are named, never shown by id): the faces of the first three and « +N » on the line, and
// a popover that lists each agent (face, name, department) with a link to its Skills tab, then « Gérer » to the skill's page. One with no
// agent known (or while the agents are not read) is its id in mono, with no link. Presenter.
import type { AgentListing } from "../../utils/assignments";

const props = defineProps<{ ids: string[]; listing: AgentListing | null | undefined; skill: string }>();
const { t } = useI18n();
const FACES = 3;
const holders = computed(() => skillHolders(props.ids, props.listing));
</script>

<template>
  <span v-if="!holders.length" class="skill-holders skill-holders--none" data-test="holders-none">{{ t("agent.skill.holdersNone") }}</span>
  <UPopover v-else :content="{ side: 'bottom', align: 'start' }" :ui="{ content: 'holders-sheet' }">
    <button type="button" class="skill-holders" :aria-label="t('agent.skill.holders', holders.length)" data-test="holders-trigger">
      <BasePersonaFace v-for="h in holders.slice(0, FACES)" :key="h.id" :persona="h.persona" small />
      <span v-if="holders.length > FACES" class="num" data-test="holders-more">+{{ holders.length - FACES }}</span>
    </button>
    <template #content>
      <div class="holders-pop" data-test="holders-pop">
        <ul class="holders-pop__list" role="list">
          <li v-for="h in holders" :key="h.id" class="holders-pop__row">
            <template v-if="h.known">
              <BasePersonaFace :persona="h.persona" small />
              <NuxtLink :to="{ path: agentPath(h.id), query: agentTabQuery('skills') }" class="holders-pop__name" data-test="holders-agent">
                <b>{{ h.name }}</b><span v-if="h.department" class="agent-title">{{ h.department }}</span>
              </NuxtLink>
            </template>
            <code v-else class="holders-pop__unknown" data-test="holders-unknown">{{ h.id }}</code>
          </li>
        </ul>
        <NuxtLink :to="skillPath(skill)" class="holders-pop__manage" data-test="holders-manage">{{ t("agent.skill.manage") }}</NuxtLink>
      </div>
    </template>
  </UPopover>
</template>
