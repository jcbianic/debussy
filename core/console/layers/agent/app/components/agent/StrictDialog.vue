<script setup lang="ts">
// The warning before an agent with no key goes strict (ADR 0098): the figures first (the account's, kept, lost, and those lost that served in
// 30 days), what it keeps (`mcp.toml`'s servers: the one asked is locked, those already called are ticked) and what it loses (the account's), and a button
// that names the act and the number (with no box ticked, the passage to no connector, and the line `mcp = []`). Focus starts on Annuler, which writes nothing. Presenter: it sends nothing, it emits `confirm`.
import type { StrictPlan } from "../../utils/agentConnectors.ts";

const props = defineProps<{ agent: string; plan: StrictPlan; asked: string[]; busy?: boolean; failure?: string }>();
const open = defineModel<boolean>("open", { required: true });
const picked = defineModel<string[]>("picked", { required: true });
defineEmits<{ confirm: [] }>();
const { t } = useI18n();
const tick = (server: string, on: boolean) => { picked.value = on ? [...picked.value, server] : picked.value.filter((s) => s !== server); };
const why = (k: StrictPlan["keeps"][number]) => (props.asked.includes(k.server) ? t("agent.connector.act.asked") : k.called ? t("agent.connector.act.filled") : "");
const initialFocus = (e: Event) => { e.preventDefault(); (e.currentTarget as HTMLElement | null)?.querySelector<HTMLElement>("[data-autofocus]")?.focus(); };
</script>

<template>
  <UModal v-model:open="open" :title="t('agent.connector.act.strictTitle', { agent })" :content="{ onOpenAutoFocus: initialFocus }">
    <template #body>
      <div class="strict" data-test="strict-dialog">
        <p class="strict__figures" data-test="strict-figures">
          <b>{{ t("agent.connector.act.strictFigures", { account: plan.account, kept: picked.length }) }}</b>
          <span class="pill" :data-tone="plan.used ? 'bad' : 'neutral'" data-test="strict-lost">{{ t("agent.connector.act.strictLost", { lost: plan.lost, used: plan.used }) }}</span>
        </p>
        <div class="strict__cols">
          <section data-test="strict-keep">
            <h4 class="agent-costs__head">{{ t("agent.connector.act.strictKeep") }}</h4>
            <ul class="holders-pop__list" role="list">
              <li v-for="k in plan.keeps" :key="k.server" data-test="strict-keep-row">
                <BaseCheck :model-value="picked.includes(k.server)" :disabled="asked.includes(k.server) || busy" @update:model-value="tick(k.server, $event)">
                  <span class="mcp-name">{{ k.server }}</span>
                  <span class="mcp-calls">{{ k.ok + k.ko ? t("agent.connector.act.calls", { n: k.ok + k.ko }) : "—" }}</span>
                  <span v-if="why(k)" class="mcp-why">{{ why(k) }}</span>
                  <span v-if="k.absent.length" class="pill" data-tone="warn" data-absent>{{ t("agent.connector.act.absentVar", { names: k.absent.join(", ") }) }}</span>
                </BaseCheck>
              </li>
            </ul>
          </section>
          <section data-test="strict-lose">
            <h4 class="agent-costs__head">{{ t("agent.connector.act.strictLoseHead") }}</h4>
            <ul class="holders-pop__list" role="list">
              <li v-for="l in plan.loses" :key="l.server" data-test="strict-lose-row">
                <UIcon name="i-lucide-circle-slash" class="icon-s" aria-hidden="true" />
                <span class="mcp-name">{{ l.server }}</span>
                <span class="mcp-calls">{{ t("agent.connector.act.calls", { n: l.ok + l.ko }) }}</span>
                <span v-if="l.to_define" class="mcp-why">{{ t("agent.connector.act.toDefine") }}</span>
              </li>
            </ul>
            <p v-if="plan.never_called" class="mcp-why" data-test="strict-never">{{ t("agent.connector.act.neverCalled", { n: plan.never_called }) }}</p>
          </section>
        </div>
        <p class="mcp-why"><UIcon name="i-lucide-clock" class="icon-s" aria-hidden="true" /> {{ t("agent.connector.act.strictNext") }}</p>
        <p v-if="!picked.length" class="mcp-why" data-test="strict-empty"><UIcon name="i-lucide-circle-slash" class="icon-s" aria-hidden="true" /> {{ t("agent.connector.act.strictEmpty") }}</p>
        <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="strict-failure">{{ failure }}</BaseNotice>
        <div class="strict__acts">
          <UButton color="neutral" variant="ghost" :label="t('agent.connector.act.strictCancel')" data-autofocus data-test="strict-cancel" @click="open = false" />
          <UButton :label="picked.length ? t('agent.connector.act.strictGo', { n: picked.length }) : t('agent.connector.act.strictGoNone')" :loading="busy" data-test="strict-go" @click="$emit('confirm')" />
        </div>
      </div>
    </template>
  </UModal>
</template>
