<script setup lang="ts">
// the views read every day are in the bar, the others under « Plus », whose button says the one that is open
import type { AgentTab, AgentTabEntry } from "../../utils/assignments";

const props = defineProps<{ tabs: AgentTabEntry[]; tab: AgentTab }>();
const emit = defineEmits<{ show: [tab: AgentTab] }>();
const { t } = useI18n();
const bar = computed(() => props.tabs.filter((x) => !x.more));
const more = computed(() => props.tabs.filter((x) => x.more));
const current = computed(() => more.value.find((x) => x.id === props.tab));
const alert = computed(() => more.value.find((x) => x.alert)?.alert);
const items = computed(() => more.value.map((x) => ({ label: x.label, title: x.hint, icon: x.id === props.tab ? "i-lucide-check" : x.alert ? "i-lucide-circle-alert" : undefined, onSelect: () => emit("show", x.id) })));
</script>

<template>
  <div class="agent-tabs" data-test="agent-tab">
    <BaseSegmented :model-value="tab" :options="bar" :label="t('agent.page.agentViewLabel')" @update:model-value="(to: AgentTab) => $emit('show', to)" />
    <UDropdownMenu :items="items" :content="{ align: 'end' }">
      <button type="button" class="agent-tabs__more" :aria-pressed="!!current" data-test="agent-tab-more">
        {{ current?.label ?? t("agent.tab.more") }}<template v-if="alert"><span class="segmented__dot" aria-hidden="true" /><span class="sr-only">{{ `, ${alert}` }}</span></template>
        <UIcon name="i-lucide-chevron-down" class="icon-s" aria-hidden="true" />
      </button>
    </UDropdownMenu>
  </div>
</template>
