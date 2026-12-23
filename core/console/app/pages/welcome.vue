<script setup lang="ts">
definePageMeta({ layout: "door" });
const { t } = useI18n();
useHead({ title: () => t("shell.welcome.tab") });
useAppearance();
const kept = useCurtain();
const tongue = useTongue();
const gateway = useGateway();
const hubOpen = useHubOpen();
const secret = ref("");
const read = ref(false);   // the fragment is read in the browser: nothing is drawn before, so that no form is shown then withdrawn
const sending = ref(false);
const failure = ref("");
const note = useWelcomeNote();

async function give(password: string) {
  sending.value = true;
  failure.value = "";
  try {
    await gateway("/api/director/welcome", { method: "POST", body: { secret: secret.value, password } });
    hubOpen.value = true;
    note.value = true;
    await navigateTo("/", { replace: true });
  } catch (e) {
    failure.value = errorText(e, tongue.value);
  } finally {
    sending.value = false;
  }
}

onMounted(() => {
  secret.value = directorKeyOf(window.location.hash);
  read.value = true;
  history.replaceState(null, "", window.location.pathname);
});
</script>

<template>
  <AppCurtain state="up" :kept="kept" starting>
    <AppWelcome v-if="read" :uninvited="!secret" :name="kept?.name" :sending="sending" :failure="failure" @give="give" />
  </AppCurtain>
</template>
