<script setup lang="ts">
// What became of the Director's answer, in three icons (remise ↗, lue ✓✓, reprise ▶) the steps reached light up; « Non reçue » with « Lui redire » when
// it is lost (`receiptView`: the domain's `lost_at` read against `now`); what the recipient said once it resumed (when `said` and not `compact`). A resumed
// receipt past its `until` draws nothing. It emits `retell` with the line of the answer. Presenter: the domain computed it, the page sends.
import type { Schemas } from "~/utils/gateway.gen";

const props = withDefaults(defineProps<{ receipt: Schemas["AnswerReceipt"]; now: number; compact?: boolean; busy?: boolean }>(), { compact: false, busy: false });
const emit = defineEmits<{ retell: [line: number] }>();
const { t } = useI18n();
const tongue = useTongue();
const view = computed(() => receiptView(props.receipt, props.now));
const kind = computed(() => (view.value.lost ? "lost" : props.receipt.step));
const WORDS = { sent: tk("shell.receipt.sent"), read: tk("shell.receipt.read"), resumed: tk("shell.receipt.resumed") } as const;
const ICONS = { sent: "i-lucide-arrow-up-right", read: "i-lucide-check-check", resumed: "i-lucide-play" } as const;
const name = computed(() => props.receipt.recipient_name);
</script>

<template>
  <p v-if="!view.hidden" class="receipt" :data-k="kind" data-test="receipt">
    <template v-if="view.lost">
      <UIcon name="i-lucide-triangle-alert" class="icon-s" />
      <b>{{ t('shell.receipt.lost', { name }) }}</b>
      <span class="num">{{ t('shell.receipt.lostTime') }}</span>
      <button type="button" class="receipt__retell" :title="t('shell.receipt.retellTitle', { name })" :disabled="busy" data-test="receipt-retell" @click="emit('retell', receipt.line)"><UIcon name="i-lucide-rotate-ccw" class="icon-s" />{{ t('shell.receipt.retell') }}</button>
    </template>
    <template v-else>
      <span class="receipt__steps" role="img" :aria-label="t('shell.receipt.label')">
        <UIcon v-for="s in (['sent', 'read', 'resumed'] as const)" :key="s" :name="ICONS[s]" class="icon-s" :title="tongue.label(WORDS[s])" :data-step="s" :data-reached="view.reached.includes(s)" />
      </span>
      <b>{{ tongue.label(WORDS[receipt.step]) }}</b>
      <span v-if="!compact && receipt.said" class="receipt__said">{{ receipt.said }}</span>
    </template>
  </p>
</template>
