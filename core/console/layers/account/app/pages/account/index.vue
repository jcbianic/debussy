<script setup lang="ts">
// Orchestrator: the Claude Code account the sessions run under (who, on which plan), its login (an address, then the code its page
// gives) and its logout; the account the instance expects; its quota (each window's share, read in the runs or by the probe). Claude
// Code is asked when the page opens, and each act answers with the account as it now is, after which the header's card, which warns
// of another account than the expected one, reads the quota again. To change account: log out, then log in.
import { accountFacts, accountVerdict } from "../../utils/account";

definePageMeta({ crumbs: [{ label: tk("account.title") }] });
const { t } = useI18n();
const { ready, account, unreadable, reload, login, starting, send, sending, loginFailure, logout, leaving, logoutFailure, expect, expecting,
  expectFailure } = useAccount();
const { quota, reload: reloadQuota, measure, measuring, measureFailure } = useAccountQuota({ look: true });
watch(() => account.value?.expected, () => reloadQuota());
await ready;
useHead({ title: () => t("account.title") });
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
      <BaseNotice v-if="!account.logged_in" tone="info" icon="i-lucide-info">
        Claude Code n'est pas connecté : aucune session ne peut tourner.{{ account.expected.email ? ` Cette instance attend ${account.expected.email}.` : "" }}
      </BaseNotice>
      <BaseFacts v-else :facts="accountFacts(account)" data-test="account-facts" />
      <AccountExpected v-if="account.logged_in" :email="account.email" :expected="account.expected" :busy="expecting" :failure="expectFailure"
                       @expect="expect" />
      <AccountQuota v-if="account.logged_in" :quota="quota" :busy="measuring" :failure="measureFailure" @measure="measure" />
      <AccountLogin v-if="!account.logged_in || account.login" :login="account.login ?? null" :starting="starting" :sending="sending"
                    :failure="loginFailure" @start="login" @send="send" />
    </template>
  </AppPage>
</template>
