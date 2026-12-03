<script setup lang="ts">
// The invitation's page (ADR 0107): `debussy director invite <login>` prints /welcome#<secret>, the secret in the fragment that no server
// receives. The Director chooses their password here; the gateway spends the invitation, sets the badge's cookie, and the console opens.
// Outside the shell and its door's middleware, like /login: nobody has a badge yet.
definePageMeta({ layout: "door" });
const { t } = useI18n();
useHead({ title: () => t("shell.welcome.tab") });
useAppearance();
const kept = useCurtain();   // the scene this browser kept, read only: a browser that never signed in has none, and sees the lake
const tongue = useTongue();
const gateway = useGateway();
const secret = ref("");
const sending = ref(false);
const failure = ref("");

async function give(password: string) {
  sending.value = true;
  failure.value = "";
  try {
    await gateway("/api/director/welcome", { method: "POST", body: { secret: secret.value, password } });
    await navigateTo("/", { replace: true });   // the invitation leaves the history
  } catch (e) {
    failure.value = errorText(e, tongue.value);
  } finally {
    sending.value = false;
  }
}

onMounted(() => {
  secret.value = directorKeyOf(window.location.hash);   // the same fragment's reading as the key's
  if (!secret.value) failure.value = t("shell.welcome.missing");
  history.replaceState(null, "", window.location.pathname);   // the secret leaves the address bar
});
</script>

<template>
  <AppCurtain state="up" :kept="kept" :status="t('shell.curtain.starting')">
    <AppWelcome :sending="sending" :failure="failure" @give="give" />
  </AppCurtain>
</template>
