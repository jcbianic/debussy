<script setup lang="ts">
// The console's door (ADR 0027, 0107): a Director's login and password once one exists (`debussy director invite`), else the key, typed here
// or brought by the link `debussy start` prints (/login#<key>), is given to the gateway, which sets the cookie of a day;
// then the page that was asked for. Drawn on the curtain's scene (card 178). Outside the shell: its header and sidebar read the gateway, which answers nobody else.
import type { Schemas } from "~/utils/gateway.gen";

definePageMeta({ layout: "door" });
const { t } = useI18n();
useHead({ title: () => t("shell.door.tab") });
useAppearance();   // the palette and the style remembered, as the shell would set them
const kept = useCurtain();   // the scene this browser kept, read only: a browser that never signed in has none, and sees the lake
const route = useRoute();
const tongue = useTongue();
const gateway = useGateway();
const { data: door, error: unread, refresh } = await useRead("director", () => gateway<Schemas["Director"]>("/api/director"));
const asks = computed(() => door.value?.asks ?? "key");
// Without a gateway there is no form that could succeed: the scene says so, and « Réessayer » reads /api/director again (card 178).
const reach = useReachable();
const retrying = ref(false);
const curtain = computed(() => doorCurtain(reach.state.value, !!unread.value, retrying.value));
async function retry() {
  retrying.value = true;
  try { await refresh(); } finally { retrying.value = false; }
}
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
  if (key && !unread.value && asks.value === "key") give({ key });
});
</script>

<template>
  <AppCurtain :state="curtain" :kept="kept" starting @retry="retry">
    <AppDoor :name="kept?.name" :version="kept?.version" :asks="asks" :sending="sending" :failure="failure" @give="give" />
  </AppCurtain>
</template>
