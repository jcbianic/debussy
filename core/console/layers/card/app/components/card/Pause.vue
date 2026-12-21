<script setup lang="ts">
// Presenter: it emits what the Director asked for (ADR 0059); the caller sends it and says what it did.
const { t } = useI18n();
const props = defineProps<{ paused: boolean; reason: string; since: string; busy: boolean; failure: string }>();
const emit = defineEmits<{ pause: [reason: string]; resume: [] }>();
const confirming = ref(false);
const why = ref("");
const hover = computed(() => [props.since ? t("card.pause.since", { time: props.since }) : "", props.reason].filter(Boolean).join(" · ") || undefined);
function cancel() { confirming.value = false; why.value = ""; }
function send() { emit("pause", why.value); cancel(); }
</script>

<template>
  <div class="cardpause">
    <template v-if="paused">
      <BasePill data-test="card-paused" :title="hover">{{ t("card.pause.paused") }}</BasePill>
      <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-circle-play" :label="t('card.pause.resume')" :loading="busy" data-test="card-resume" @click="emit('resume')" />
    </template>
    <UButton v-else-if="!confirming" size="xs" color="neutral" variant="outline" icon="i-lucide-snowflake" :title="t('card.pause.put')" :aria-label="t('card.pause.put')" data-test="card-pause" @click="confirming = true">
      <span class="card-head__label">{{ t("card.pause.short") }}</span>
    </UButton>
    <template v-else>
      <UInput v-model="why" size="sm" class="cardpause__reason" :placeholder="t('card.pause.why')" :aria-label="t('card.pause.reason')" data-test="card-pause-reason" />
      <UButton size="sm" color="neutral" icon="i-lucide-snowflake" :label="t('card.pause.confirm')" :loading="busy" data-test="card-pause-confirm" @click="send" />
      <UButton size="sm" color="neutral" variant="ghost" :label="t('card.cancel')" data-test="card-pause-cancel" @click="cancel" />
    </template>
    <span v-if="failure" class="cardpause__failure" role="alert" data-test="card-pause-failure">{{ failure }}</span>
  </div>
</template>
