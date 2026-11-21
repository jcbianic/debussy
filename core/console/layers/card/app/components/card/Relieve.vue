<script setup lang="ts">
// Relieving a card's handler (ADR 0042, D5), at the foot of its agents in the rail: a button, then its confirmation, which asks why
// (the journal keeps it) and can be cancelled. Presenter: it emits what the Director asked for, the caller sends it and says what it did.
const { t } = useI18n();
defineProps<{ busy: boolean; failure: string }>();
const emit = defineEmits<{ relieve: [reason: string] }>();
const confirming = ref(false);
const why = ref("");
function cancel() { confirming.value = false; why.value = ""; }
function send() { if (why.value.trim()) { emit("relieve", why.value.trim()); cancel(); } }
</script>

<template>
  <div class="cardrelieve">
    <UButton v-if="!confirming" size="xs" color="neutral" variant="outline" icon="i-lucide-repeat-2" :label="t('card.relieve.put')" :title="t('card.relieve.hint')" data-test="card-relieve" @click="confirming = true" />
    <form v-else class="cardrelieve__form" @submit.prevent="send">
      <UInput v-model="why" size="sm" :placeholder="t('card.relieve.why')" :aria-label="t('card.relieve.reason')" data-test="card-relieve-reason" />
      <UButton type="submit" size="sm" color="neutral" icon="i-lucide-repeat-2" :label="t('card.relieve.confirm')" :loading="busy" :disabled="!why.trim()" data-test="card-relieve-confirm" />
      <UButton size="sm" color="neutral" variant="ghost" :label="t('card.cancel')" data-test="card-relieve-cancel" @click="cancel" />
    </form>
    <span v-if="failure" class="cardrelieve__failure" role="alert" data-test="card-relieve-failure">{{ failure }}</span>
  </div>
</template>
