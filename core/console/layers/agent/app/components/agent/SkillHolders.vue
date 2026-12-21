<script setup lang="ts">
// agents are named, never shown by id
import type { AgentListing } from "../../utils/assignments";

const props = defineProps<{ ids: string[]; listing: AgentListing | null | undefined; skill?: string; tab?: "skills" | "connectors" }>();
const { t } = useI18n();
const FACES = 3;
const holders = computed(() => skillHolders(props.ids, props.listing));
const connectors = computed(() => props.tab === "connectors");
</script>

<template>
  <span v-if="!holders.length" class="skill-holders skill-holders--none" data-test="holders-none">{{ connectors ? t("agent.connector.catalogue.noAgent") : t("agent.skill.holdersNone") }}</span>
  <UPopover v-else :content="{ side: 'bottom', align: 'start' }" :ui="{ content: 'holders-sheet' }">
    <button type="button" class="skill-holders" :aria-label="connectors ? t('agent.connector.catalogue.agentsOf', holders.length) : t('agent.skill.holders', holders.length)" data-test="holders-trigger">
      <BasePersonaFace v-for="h in holders.slice(0, FACES)" :key="h.id" :persona="h.persona" size="s" />
      <span v-if="holders.length > FACES" class="num" data-test="holders-more">+{{ holders.length - FACES }}</span>
    </button>
    <template #content>
      <div class="holders-pop" data-test="holders-pop">
        <ul class="holders-pop__list" role="list">
          <li v-for="h in holders" :key="h.id" class="holders-pop__row">
            <template v-if="h.known">
              <BasePersonaFace :persona="h.persona" size="s" />
              <NuxtLink :to="{ path: agentPath(h.id), query: agentTabQuery(connectors ? 'connectors' : 'skills') }" class="holders-pop__name" data-test="holders-agent">
                <b>{{ h.name }}</b><BaseRole :title="h.title" :description="h.description" />
              </NuxtLink>
            </template>
            <code v-else class="holders-pop__unknown" data-test="holders-unknown">{{ h.id }}</code>
          </li>
        </ul>
        <NuxtLink v-if="skill" :to="skillPath(skill)" class="holders-pop__manage" data-test="holders-manage">{{ t("agent.skill.manage") }}</NuxtLink>
      </div>
    </template>
  </UPopover>
</template>
