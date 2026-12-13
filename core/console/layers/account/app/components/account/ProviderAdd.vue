<script setup lang="ts">
// The way to add a provider (card 463, T3b), in the page and not in a window: a button that opens the choice, among the providers not yet added,
// each with its logo. Presenter: it knows the harnesses it is given and nothing of the ledger; `pick` says which one. Without any provider added
// it is the page's empty state, with its words.
import type { Account, AccountKey } from "../../utils/account";
defineProps<{ left: string[]; empty: boolean; busy: boolean; failure: string; found?: Record<string, Account | AccountKey> }>();
const emit = defineEmits<{ pick: [harness: string]; open: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const picking = ref(false);
function pick(harness: string) { picking.value = false; emit("pick", harness); }
</script>

<template>
  <div v-if="left.length" :class="empty ? 'blank' : 'adder'" :data-test="empty ? 'providers-empty' : 'providers-adder'">
    <template v-if="empty">
      <p class="blank__title">{{ t("account.empty.title") }}</p>
      <p class="account-hint">{{ t("account.empty.said") }}</p>
    </template>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
    <UButton v-if="!picking" :color="empty ? 'primary' : 'neutral'" :variant="empty ? 'solid' : 'outline'" icon="i-lucide-plus" :label="t('account.add.button')"
             :loading="busy" data-test="provider-add" @click="picking = true; emit('open')" />
    <div v-else class="picker" role="group" :aria-label="t('account.add.choose')">
      <p class="picker__title">{{ t("account.add.button") }}</p>
      <button v-for="harness in left" :key="harness" type="button" class="picker__opt" :data-test="`provider-pick-${harness}`" @click="pick(harness)">
        <AccountProviderLogo :mark="providerIdentity(harness).mark" />
        <b>{{ tongue.label(providerIdentity(harness).name) }}</b>
        <small v-if="found?.[harness]" class="picker__found" :data-test="`provider-found-${harness}`">{{ providerFound(found[harness], tongue) }}</small>
        <UIcon name="i-lucide-chevron-right" aria-hidden="true" />
      </button>
      <div class="picker__acts"><UButton color="neutral" variant="ghost" size="sm" :label="t('account.cancel')" data-test="provider-add-no" @click="picking = false" /></div>
    </div>
  </div>
</template>
