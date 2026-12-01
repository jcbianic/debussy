<script setup lang="ts">
// Orchestrator: the accounts the sessions run under. Claude Code's (who, on which plan), its login (an address, then the code its page
// gives) and its logout; the account the instance expects; its quota (each window's share, read in the runs or by the probe). Claude
// Code is asked when the page opens, and each act answers with the account as it now is, after which the header's card, which warns
// of another account than the expected one, reads the quota again. To change account: log out, then log in. Then Mistral Vibe's, a
// key in the instance's folder (its section is read, and acts, apart from Claude Code's: one failing does not hide the other).
import { accountFacts, accountVerdict } from "../../utils/account";

definePageMeta({ crumbs: [{ label: tk("account.title") }] });
const { t } = useI18n();
const tongue = useTongue();
const { ready, account, unreadable, reload, login, starting, send, sending, loginFailure, logout, leaving, logoutFailure, expect, expecting,
  expectFailure } = useAccount();
const mistral = useAccountKey();
const { quota, reload: reloadQuota, measure, measuring, measureFailure } = useAccountQuota({ look: true });
const allowance = useAccountQuota({ harness: "vibe", look: true });
watch(() => account.value?.expected, () => reloadQuota());
watch(() => mistral.account.value?.logged_in, () => allowance.measure());   // an act on the key (log in, log out): Mistral's month is read again, free
await Promise.all([ready, mistral.ready]);
const now = useNow();   // since when the quota and the key were read, drawn alike by the server and the browser
useHead({ title: () => t("account.title") });
</script>

<template>
  <AppPage>
    <template #title>{{ t("account.page") }}</template>
    <template v-if="account" #meta>
      <BaseMeta><BasePill :tone="accountVerdict(account, tongue).tone" data-test="account-verdict">{{ accountVerdict(account, tongue).text }}</BasePill></BaseMeta>
    </template>
    <template v-if="account?.logged_in" #actions>
      <AccountLogout :busy="leaving" @logout="logout" />
    </template>
    <h2 class="account-heading" data-test="account-claude-title">{{ t("account.claude") }}</h2>
    <template v-if="unreadable">
      <BaseNotice tone="bad" icon="i-lucide-unplug">{{ unreadable }}</BaseNotice>
      <div><UButton color="neutral" variant="outline" icon="i-lucide-refresh-cw" :label="t('account.retry')" @click="reload()" /></div>
    </template>
    <template v-else-if="account">
      <BaseNotice v-if="logoutFailure" tone="bad" icon="i-lucide-circle-alert">{{ logoutFailure }}</BaseNotice>
      <BaseNotice v-if="!account.logged_in" tone="info" icon="i-lucide-info">
        {{ t("account.notConnected", { expects: account.expected.email ? t("account.expectsEmail", { email: account.expected.email }) : "" }) }}
      </BaseNotice>
      <BaseFacts v-else :facts="accountFacts(account, tongue)" data-test="account-facts" />
      <AccountExpected v-if="account.logged_in" :email="account.email" :expected="account.expected" :busy="expecting" :failure="expectFailure"
                       @expect="expect" />
      <AccountQuota v-if="account.logged_in" :quota="quota" :now="now" :busy="measuring" :failure="measureFailure" @measure="measure" />
      <AccountLogin v-if="!account.logged_in || account.login" :login="account.login ?? null" :starting="starting" :sending="sending"
                    :failure="loginFailure" @start="login" @send="send" />
    </template>
    <BaseNotice v-if="mistral.unreadable.value" tone="bad" icon="i-lucide-unplug">{{ mistral.unreadable.value }}</BaseNotice>
    <AccountKey v-else-if="mistral.account.value" :now="now" :account="mistral.account.value" :starting="mistral.starting.value" :sending="mistral.sending.value"
                :failure="mistral.loginFailure.value" :leaving="mistral.leaving.value" :logout-failure="mistral.logoutFailure.value"
                :checking="mistral.checking.value" :check="mistral.check.value" :check-failure="mistral.checkFailure.value"
                @start="mistral.login" @send="mistral.send" @logout="mistral.logout" @check="mistral.verify">
      <AccountAllowance :quota="allowance.quota.value" :now="now" :busy="allowance.measuring.value" :failure="allowance.measureFailure.value" @measure="allowance.measure" />
    </AccountKey>
  </AppPage>
</template>
