<script setup lang="ts">
import type { DemandAgent, DemandChoice, DemandForm } from "~/utils/demand";

const props = defineProps<{ choices: readonly DemandChoice[]; boards: readonly { id: string; name: string }[]; agents: readonly DemandAgent[]; busy: boolean; error: string }>();
const open = defineModel<boolean>("open", { required: true });
const form = defineModel<DemandForm>("form", { required: true });
const set = (patch: Partial<DemandForm>) => { form.value = { ...form.value, ...patch }; };
const AMONG = [{ id: "version", key: tk("shell.home.demand.version") }, { id: "last", key: tk("shell.home.demand.last") }, { id: "all", key: tk("shell.home.demand.all") }] as const;
const { t } = useI18n();
const label = useLabel();
const among = computed(() => AMONG.map((a) => ({ id: a.id, label: label(a.key) })));
const kinds = computed(() => props.choices.map((c) => ({ id: c.id, label: c.label, disabled: c.disabled, hint: c.hint })));
defineEmits<{ submit: [] }>();
</script>

<template>
  <BaseFormDialog v-model:open="open" :title="t('shell.home.demand.title')" :submit="t('shell.home.demand.send')" :busy="busy" :error="error" :ready="demandReady(form)" data-test="home-demand-dialog" @submit="$emit('submit')">
    <p class="field-hint" data-test="home-demand-when">{{ t('shell.home.demand.when') }}</p>
    <p v-if="form.kind === ''" class="home-demand__none" data-test="home-demand-none">{{ t('shell.home.demand.none') }}</p>
    <UFormField :label="t('shell.home.demand.to')">
      <BaseSegmented :model-value="form.kind || undefined as never" :options="kinds" :label="t('shell.home.demand.to')" data-test="home-demand-kind" @update:model-value="(k) => set({ kind: k })" />
    </UFormField>
    <UFormField v-if="form.kind === 'board'" :label="t('shell.home.demand.boardField')">
      <BaseSelect :model-value="form.board" :options="boards.map((b) => ({ id: b.id, label: b.name }))" data-test="home-demand-board" @update:model-value="(board) => set({ board })" />
    </UFormField>
    <template v-if="form.kind === 'learn'">
      <UFormField :label="t('shell.home.demand.agentField')">
        <BaseSelect :model-value="form.agent" :options="agents" :placeholder="t('shell.home.demand.agentPlaceholder')" data-test="home-demand-agent" @update:model-value="(agent) => set({ agent })" />
      </UFormField>
      <UFormField :label="t('shell.home.demand.among')" :help="t('shell.home.demand.learnHelp')">
        <BaseSegmented :model-value="form.among" :options="among" :label="t('shell.home.demand.among')" data-test="home-demand-among" @update:model-value="(a) => set({ among: a })" />
      </UFormField>
      <UFormField v-if="form.among === 'last'" :label="t('shell.home.demand.howMany')">
        <UInput type="number" :min="1" :max="100" :model-value="form.last" data-test="home-demand-last" @update:model-value="(v) => set({ last: Math.max(1, Math.min(100, Math.trunc(Number(v)) || 1)) })" />
      </UFormField>
    </template>
    <UFormField v-if="form.kind === 'board' || form.kind === 'instance'" :label="t('shell.home.demand.text')" :help="form.text.trim() ? undefined : t('shell.home.demand.write')">
      <BaseComposer surface="reply" mode="form" :model-value="form.text" :placeholder="form.kind === 'board' ? t('shell.home.demand.boardText') : t('shell.home.demand.instanceText')" autofocus data-test="home-demand-text" @update:model-value="(v) => set({ text: v })" @submit="demandReady(form) && $emit('submit')" />
    </UFormField>
  </BaseFormDialog>
</template>
