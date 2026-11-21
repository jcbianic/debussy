<script setup lang="ts">
// The account this instance expects (kept in its ledger), on the Compte page: none, this one, or another one, and then a warning:
// the sessions consume the quota of the account Claude Code is logged in to. Presenter: the page sets it (`expect`, "" none).
import type { AccountExpected } from "../../utils/account";

const { t } = useI18n();
const tongue = useTongue();
defineProps<{ email: string; expected: AccountExpected; busy: boolean; failure: string }>();
const emit = defineEmits<{ expect: [email: string] }>();
</script>

<template>
  <section class="account-expected" data-test="account-expected">
    <h2>{{ t("account.instance") }}</h2>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
    <template v-if="expected.differs">
      <BaseNotice tone="warn" icon="i-lucide-user-x">{{ accountExpectedSaid(expected, tongue) }}</BaseNotice>
      <p class="account-hint">{{ t("account.reconnect", { email: expected.email }) }}</p>
      <div>
        <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-user-check" :label="t('account.expectEmail', { email })" :loading="busy"
                 data-test="account-expect" @click="emit('expect', email)" />
      </div>
    </template>
    <template v-else-if="expected.email">
      <p class="account-hint">{{ t("account.expectsThis") }}</p>
      <div>
        <UButton color="neutral" variant="ghost" size="sm" :label="t('account.expectNone')" :loading="busy" data-test="account-expect-none"
                 @click="emit('expect', '')" />
      </div>
    </template>
    <template v-else>
      <p class="account-hint">{{ t("account.expectsNothing") }}</p>
      <div>
        <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-user-check" :label="t('account.expectThis')"
                 :loading="busy" data-test="account-expect" @click="emit('expect', email)" />
      </div>
    </template>
  </section>
</template>
