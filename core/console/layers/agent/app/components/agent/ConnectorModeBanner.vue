<script setup lang="ts">
const props = defineProps<{ to: "account" | "none"; servers: string[]; busy?: boolean }>();
defineEmits<{ confirm: []; cancel: [] }>();
const { t } = useI18n();
const named = computed(() => props.servers.join(", "));
const account = computed(() => props.to === "account");
const focus = (el: unknown) => { (el as { $el?: HTMLElement } | null)?.$el?.focus?.(); };
</script>

<template>
  <div class="notice" data-tone="warn" role="group" :aria-label="account ? t('agent.connector.act.backTitle') : t('agent.connector.act.noneTitle')" data-test="mode-banner">
    <UIcon :name="account ? 'i-lucide-cloud' : 'i-lucide-circle-slash'" class="icon-m" aria-hidden="true" />
    <div class="mcp-band">
      <span v-if="account">{{ servers.length ? t("agent.connector.act.backNamed", { names: named }, servers.length) : t("agent.connector.act.backNothing") }}</span>
      <span v-else>{{ t("agent.connector.act.noneNamed", { names: named }, servers.length) }}</span>
      <span class="strict__acts">
        <UButton :ref="focus" color="neutral" variant="ghost" :label="t('agent.connector.act.strictCancel')" data-autofocus data-test="mode-cancel" @click="$emit('cancel')" />
        <UButton color="neutral" variant="outline" :icon="account ? 'i-lucide-cloud' : 'i-lucide-circle-slash'" :label="account ? t('agent.connector.act.back') : t('agent.connector.act.strictGoNone')" :loading="busy" data-test="mode-go" @click="$emit('confirm')" />
      </span>
    </div>
  </div>
</template>
