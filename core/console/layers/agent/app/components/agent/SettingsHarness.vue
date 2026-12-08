<script setup lang="ts">
// The harness group of an agent's settings: two halves, each with its logo (`BaseSegmented`, one `image` each). A harness that cannot launch is
// greyed, its reason (`why`) in the tooltip and to screen readers, and said again under the group with the link to the account. Clicking the
// other one opens the confirmation in the fold (`BaseFold` carries no popover): what is reset to default, what that harness does not hold of
// this agent, then « Passer à … » emits `edit({ harness })`, « Annuler » or Escape close it and give the focus back to the harness in place.
// This is the one write that asks first. After a success the page says what was dropped; on a refusal, why, and that the agent stays put.
import type { AgentDetail, AgentView } from "../../utils/assignments";
import { harnessShown } from "../../../../../app/utils/provider.ts";
import { tk, type MessageKey } from "../../../../../app/utils/i18n.ts";

const props = defineProps<{ agent: AgentView; harnesses: AgentDetail["harnesses"]; busy?: boolean; refused?: string; dropped?: { key: string; value: string }[] }>();
const emit = defineEmits<{ edit: [change: { harness: string }] }>();
const label = useLabel();
const { t } = useI18n();
const current = computed(() => props.agent.harness ?? "claude");
const name = (id: string) => label(harnessShown(id).label);
const options = computed(() => props.harnesses.map((h) => ({
  id: h.harness, label: name(h.harness), image: harnessShown(h.harness).logo, ...(h.why ? { disabled: true, hint: h.why } : {}),
})));
const reason = computed(() => props.harnesses.find((h) => h.harness !== current.value && h.why)?.why ?? "");

const KEY: Record<string, MessageKey> = { model: tk("agent.settings.confirm.key.model"), effort: tk("agent.settings.confirm.key.effort") };
const UNHELD: Record<string, MessageKey> = { pattern: tk("agent.settings.unheld.pattern"), connector: tk("agent.settings.unheld.connector"), hook: tk("agent.settings.unheld.hook"), plugin: tk("agent.settings.unheld.plugin"), relief: tk("agent.settings.unheld.relief") };
const asked = ref("");   // the harness the confirmation is about, "" when closed
const root = ref<HTMLElement | null>(null);
const target = computed(() => props.harnesses.find((h) => h.harness === asked.value));
const ask = (id: string) => {
  if (id === current.value || props.harnesses.find((h) => h.harness === id)?.why) return;
  asked.value = id;
  nextTick(() => root.value?.querySelector<HTMLButtonElement>("[data-test=agent-harness-go]")?.focus());
};
const close = () => {
  asked.value = "";
  nextTick(() => root.value?.querySelector<HTMLButtonElement>("[aria-pressed=true]")?.focus());
};
const confirm = () => { const harness = asked.value; asked.value = ""; emit("edit", { harness }); };
const keyName = (k: string) => { const key = KEY[k]; return key ? label(key) : k; };
const unheldKind = (kind: string) => { const key = UNHELD[kind]; return key ? label(key) : kind; };
const droppedText = computed(() => {
  const d = props.dropped ?? [];
  const harness = name(current.value);
  if (d.length === 2) return t("agent.settings.dropped", { model: d.find((k) => k.key === "model")?.value ?? "", effort: d.find((k) => k.key === "effort")?.value ?? "", harness });
  return d.length ? t("agent.settings.droppedOne", { key: keyName(d[0]!.key), value: d[0]!.value, harness }) : "";
});
</script>

<template>
  <div ref="root" class="agent-set" data-test="agent-harness-block">
    <p class="agent-set__label">{{ $t('agent.settings.harness') }}</p>
    <BaseSegmented class="segmented--harness" :model-value="current" :options="options" :label="$t('agent.settings.harness')" :busy="busy" data-test="agent-harness" @update:model-value="ask" />
    <p v-if="reason" class="agent-set__source" data-test="agent-harness-why"><UIcon name="i-lucide-plug-zap" class="icon-s" /><span>{{ reason }} <NuxtLink to="/account">{{ $t('agent.settings.account') }}</NuxtLink></span></p>
    <div v-if="target" class="agent-confirm" role="group" :aria-label="$t('agent.settings.confirm.title', { name: agent.shown, harness: name(asked) })" data-test="agent-harness-confirm" @keydown.esc.stop="close">
      <p class="agent-confirm__title">{{ $t('agent.settings.confirm.title', { name: agent.shown, harness: name(asked) }) }}</p>
      <p class="agent-confirm__label">{{ $t('agent.settings.confirm.drops') }}</p>
      <ul v-if="target.drops.length" class="agent-confirm__list"><li v-for="k in target.drops" :key="k.key">{{ keyName(k.key) }} <code>{{ k.value }}</code></li></ul>
      <p v-else class="agent-confirm__none">{{ $t('agent.settings.confirm.none', { what: $t('agent.settings.confirm.noneDrops') }) }}</p>
      <p class="agent-confirm__label">{{ $t('agent.settings.confirm.unheld', { harness: name(asked) }) }}</p>
      <ul v-if="target.unheld.length" class="agent-confirm__list"><li v-for="u in target.unheld" :key="u.kind + u.name">{{ unheldKind(u.kind) }} <code v-if="u.name">{{ u.name }}</code></li></ul>
      <p v-else class="agent-confirm__none">{{ $t('agent.settings.confirm.none', { what: $t('agent.settings.confirm.noneUnheld') }) }}</p>
      <div class="agent-confirm__actions">
        <UButton size="xs" :label="$t('agent.settings.confirm.go', { harness: name(asked) })" data-test="agent-harness-go" @click="confirm" />
        <UButton size="xs" color="neutral" variant="ghost" :label="$t('agent.settings.confirm.cancel')" data-test="agent-harness-cancel" @click="close" />
      </div>
    </div>
    <BaseNotice v-if="droppedText" tone="info" icon="i-lucide-info" data-test="agent-harness-dropped">{{ droppedText }}</BaseNotice>
    <BaseNotice v-if="refused" tone="bad" icon="i-lucide-triangle-alert" data-test="agent-harness-refused">{{ $t('agent.settings.refused', { why: refused, name: agent.shown }) }} <NuxtLink to="/account">{{ $t('agent.settings.account') }}</NuxtLink></BaseNotice>
  </div>
</template>
