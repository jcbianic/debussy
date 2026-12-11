<script setup lang="ts">
// The logins region of the Instance page (card 449): reads the logins through useInstanceLogins, once and after its acts, and draws them
// (`InstanceLogins`), with the form that invites from the hub's machine (`InstanceLoginsInvite`). The link is composed here, from the
// origin the page was opened at, and only after an invitation (so on the client). A read that fails is said, with a way to read again.

const { logins, error, refresh, invite, revoke } = useInstanceLogins();
const tongue = useTongue();
const { t } = useI18n();
const link = ref("");
const issued = ref("");
const refused = ref("");
const busy = ref(false);
const revokeRefused = ref("");
const revokeRefusedFor = ref("");
const loopback = ref(false);

async function act(login: string, name: string) {
  busy.value = true;
  refused.value = "";
  try {
    const { secret } = await invite(login, name);
    link.value = invitationLink(location.origin, secret);
    issued.value = login;
    loopback.value = isLoopback(location.origin);
  } catch (e) {
    link.value = "";
    issued.value = "";
    refused.value = errorText(e, tongue.value);
  } finally {
    busy.value = false;
  }
}

async function drop(login: string) {
  busy.value = true;
  revokeRefused.value = "";
  revokeRefusedFor.value = login;
  try {
    await revoke(login);
  } catch (e) {
    revokeRefused.value = errorText(e, tongue.value);
  } finally {
    busy.value = false;
  }
}
/** « Inviter un Directeur » from a refusal: the form's first field. */
function towardInvite() {
  const field = document.querySelector<HTMLInputElement>("[data-test=invite-login]");
  field?.scrollIntoView?.({ block: "center" });
  field?.focus();
}
</script>

<template>
  <div v-if="logins" class="instance-logins-region">
    <InstanceLogins :logins="logins" :refused="revokeRefused" :refused-for="revokeRefusedFor" :busy="busy" @renew="(login: string) => act(login, '')" @revoke="drop" @invite="towardInvite" />
    <InstanceLoginsInvite v-if="logins.manages" :logins="logins.logins" :link="link" :issued="issued" :refused="refused" :busy="busy" :loopback="loopback" @invite="act" />
  </div>
  <section v-else-if="error" class="instance-panel" :aria-label="t('instance.logins.label')" data-test="logins-error">
    <p class="instance-panel__hint" data-tone="bad">{{ t("instance.logins.error") }}</p>
    <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-refresh-cw" :label="t('instance.logins.retry')" data-test="logins-retry" @click="refresh()" />
  </section>
</template>
