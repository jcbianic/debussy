<script setup lang="ts">
// The account this instance expects (kept in its ledger), on the Compte page: none, this one, or another one, and then a warning:
// the sessions consume the quota of the account Claude Code is logged in to. Presenter: the page sets it (`expect`, "" none).
import type { AccountExpected } from "../../utils/account";

defineProps<{ email: string; expected: AccountExpected; busy: boolean; failure: string }>();
const emit = defineEmits<{ expect: [email: string] }>();
</script>

<template>
  <section class="account-expected" data-test="account-expected">
    <h2>Compte de l'instance</h2>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
    <template v-if="expected.differs">
      <BaseNotice tone="warn" icon="i-lucide-user-x">{{ accountExpectedSaid(expected) }}</BaseNotice>
      <p class="account-hint">Reconnectez Claude Code à {{ expected.email }} (se déconnecter, puis se connecter), ou attendez ce compte-ci.</p>
      <div>
        <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-user-check" :label="`Attendre ${email}`" :loading="busy"
                 data-test="account-expect" @click="emit('expect', email)" />
      </div>
    </template>
    <template v-else-if="expected.email">
      <p class="account-hint">Cette instance attend ce compte : Debussy vous avertit si Claude Code se connecte à un autre.</p>
      <div>
        <UButton color="neutral" variant="ghost" size="sm" label="Ne plus attendre de compte" :loading="busy" data-test="account-expect-none"
                 @click="emit('expect', '')" />
      </div>
    </template>
    <template v-else>
      <p class="account-hint">Cette instance n'attend aucun compte : rien ne vous avertit si Claude Code se connecte à un autre.</p>
      <div>
        <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-user-check" label="Attendre ce compte pour cette instance"
                 :loading="busy" data-test="account-expect" @click="emit('expect', email)" />
      </div>
    </template>
  </section>
</template>
