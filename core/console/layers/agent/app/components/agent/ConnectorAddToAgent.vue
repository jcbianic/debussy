<script setup lang="ts">
// « Ajouter à un agent » (ADR 0098), the connectors' « Installer sur… »: an icon that opens the agents the instance has a file for, each ticked where its key
// names the server, with its mode; ticking attaches, unticking detaches, and the note says the effect comes at the agent's next mission. An agent whose
// harness ignores `mcp` is disabled and says why. A server no file defines has no act. Presenter: it emits `attach` and `detach` with the agent's id.
import { connectorMode, connectorTargets, type ConnectorEntry } from "../../utils/agentConnectors.ts";
import type { AgentListing } from "../../utils/assignments";

const SEARCH_FROM = 8;
const props = defineProps<{ entry: ConnectorEntry; listing: AgentListing | null | undefined; busy?: boolean }>();
const emit = defineEmits<{ attach: [agent: string]; detach: [agent: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const text = ref("");
const targets = computed(() => connectorTargets(props.listing, props.entry));
const shown = computed(() => candidatesMatching(targets.value.map((x) => ({ id: x.id, name: x.name })), text.value).map((c) => targets.value.find((x) => x.id === c.id)!));
const tick = (agent: string, on: boolean) => (on ? emit("attach", agent) : emit("detach", agent));
</script>

<template>
  <UPopover v-if="entry.defined" :content="{ side: 'bottom', align: 'end' }" :ui="{ content: 'holders-sheet' }">
    <UButton size="xs" color="neutral" variant="ghost" icon="i-lucide-user-plus" :aria-label="t('agent.connector.act.addTo')" :title="t('agent.connector.act.addTo')" data-test="add-trigger" />
    <template #content>
      <div class="holders-pop" data-test="add-pop">
        <template v-if="targets.length">
          <UInput v-if="targets.length > SEARCH_FROM" v-model="text" icon="i-lucide-search" :placeholder="t('agent.libraryPage.installSearch')" :aria-label="t('agent.libraryPage.installSearch')" data-test="add-search" />
          <ul class="holders-pop__list" role="list">
            <li v-for="a in shown" :key="a.id" data-test="add-agent" :data-agent="a.id">
              <BaseCheck :model-value="a.named" :disabled="busy || a.unread" @update:model-value="tick(a.id, $event)">
                {{ a.name }}
                <span class="pill" data-outline :data-mode="a.mode"><UIcon :name="connectorMode(a.mode, tongue).icon" class="icon-s" aria-hidden="true" />{{ connectorMode(a.mode, tongue).label }}</span>
              </BaseCheck>
              <span v-if="a.unread" class="agent-title" data-test="add-unread">{{ t("agent.connector.act.unreadWhy") }}</span>
            </li>
          </ul>
          <p class="agent-title" data-test="add-note">{{ t("agent.connector.act.addNote") }}</p>
        </template>
        <BaseEmpty v-else data-test="add-none">{{ t("agent.libraryPage.installNoAgent") }}</BaseEmpty>
      </div>
    </template>
  </UPopover>
</template>
