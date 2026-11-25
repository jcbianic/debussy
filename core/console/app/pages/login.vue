<script setup lang="ts">
// The console's door (ADR 0027): the Director's login once they have set it (`debussy director password`), else their key, typed here
// or brought by the link `debussy start` prints (/login#<key>), is given to the gateway, which sets the cookie of a session of a day;
// then the page that was asked for. Drawn on the curtain's scene (card 178). Outside the shell: its header and sidebar read the gateway, which answers nobody else.
import type { Schemas } from "~/utils/gateway.gen";

definePageMeta({ layout: false });
const { t } = useI18n();
useHead({ title: () => t("shell.door.tab") });
useAppearance();   // the palette and the style remembered, as the shell would set them
const route = useRoute();
const tongue = useTongue();
const gateway = useGateway();
const { data: door } = await useAsyncData("director", () => gateway<Schemas["Director"]>("/api/director"));
const asks = computed(() => door.value?.asks ?? "key");
const sending = ref(false);
const failure = ref("");

async function give(opening: Schemas["Opening"]) {
  sending.value = true;
  failure.value = "";
  try {
    await gateway("/api/director", { method: "POST", body: opening });
    await navigateTo(directorReturn(route.query.then), { replace: true });   // the link, its key with it, leaves the history
  } catch (e) {
    failure.value = errorText(e, tongue.value);
  } finally {
    sending.value = false;
  }
}

onMounted(() => {
  const key = directorKeyOf(window.location.hash);
  if (key && asks.value === "key") give({ key });
});
</script>

<template>
  <AppCurtain state="up">
    <AppDoor :asks="asks" :sending="sending" :failure="failure" @give="give" />
  </AppCurtain>
</template>
