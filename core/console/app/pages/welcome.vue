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
const sending = ref(false);
const failure = ref("");

async function give(password: string) {
  sending.value = true;
  failure.value = "";
  try {
    await gateway("/api/director/welcome", { method: "POST", body: { secret: secret.value, password } });
    hubOpen.value = true;
    await navigateTo("/", { replace: true });
  } catch (e) {
    failure.value = errorText(e, tongue.value);
  } finally {
    sending.value = false;
  }
}

onMounted(() => {
  secret.value = directorKeyOf(window.location.hash);
  if (!secret.value) failure.value = t("shell.welcome.missing");
  history.replaceState(null, "", window.location.pathname);
});
</script>

<template>
  <AppCurtain state="up" :kept="kept" starting>
    <AppWelcome :name="kept?.name" :sending="sending" :failure="failure" @give="give" />
  </AppCurtain>
</template>
