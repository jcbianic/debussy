<script setup lang="ts">
// who writes the connectors, by a link to its page when an agent holds that post; the file's name comes last, as a sub-text
import type { AgentListing } from "../../utils/assignments";

const props = defineProps<{ listing: AgentListing | null | undefined }>();
const { t } = useI18n();
const FILE = "mcp.toml";
const to = computed(() => instanceStewardPath(props.listing));
</script>

<template>
  <span data-test="connector-ask"><NuxtLink v-if="to" :to="to" class="link-button">{{ t("agent.connector.catalogue.ask") }}</NuxtLink><template v-else>{{ t("agent.connector.catalogue.ask") }}</template> <code class="agent-title">{{ FILE }}</code></span>
</template>
