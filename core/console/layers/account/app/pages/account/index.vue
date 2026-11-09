<script setup lang="ts">
// Orchestrator: the Claude Code account the sessions run under (who, on which plan), its login (an address, then the code its page
// gives) and its logout; its quota (each window's share, read in the runs or by the probe). Claude Code is asked when the page opens,
// and each act answers with the account as it now is.
import { accountFacts, accountVerdict } from "../../utils/account";

definePageMeta({ crumbs: [{ label: "Compte" }] });
const { ready, account, unreadable, reload, login, starting, send, sending, loginFailure, logout, leaving, logoutFailure } = useAccount();
const { quota, measure, measuring, measureFailure } = useAccountQuota({ look: true });
await ready;
useHead({ title: "Compte · Debussy" });
</script>

<template>
  <AppPage>
    <template #title>Compte Claude Code</template>
    <template v-if="account" #meta>
      <BaseMeta><BasePill :tone="accountVerdict(account).tone" data-test="account-verdict">{{ accountVerdict(account).text }}</BasePill></BaseMeta>
    </template>
    <template v-if="account?.logged_in" #actions>
      <AccountLogout :busy="leaving" @logout="logout" />
    </template>
    <template v-if="unreadable">
      <BaseNotice tone="bad" icon="i-lucide-unplug">{{ unreadable }}</BaseNotice>
      <div><UButton color="neutral" variant="outline" icon="i-lucide-refresh-cw" label="Réessayer" @click="reload()" /></div>
    </template>
    <template v-else-if="account">
      <BaseNotice v-if="logoutFailure" tone="bad" icon="i-lucide-circle-alert">{{ logoutFailure }}</BaseNotice>
      <BaseNotice v-if="!account.logged_in" tone="info" icon="i-lucide-info">Claude Code n'est pas connecté : aucune session ne peut tourner.</BaseNotice>
      <BaseFacts v-else :facts="accountFacts(account)" data-test="account-facts" />
      <AccountQuota v-if="account.logged_in" :quota="quota" :busy="measuring" :failure="measureFailure" @measure="measure" />
      <AccountLogin :login="account.login ?? null" :logged-in="account.logged_in" :starting="starting" :sending="sending" :failure="loginFailure"
                    @start="login" @send="send" />
    </template>
  </AppPage>
</template>
