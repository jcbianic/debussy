<script setup lang="ts">
// The console's door (ADR 0027, 0107): a Director's login and password, given to the gateway, which sets the cookie of a day; then the
// page that was asked for. The key opens nothing here: on a hub with no login the page shows the form that founds the first one with it
// (POST /director/found, card 413), the key coming from the link's fragment, which leaves the address bar. Drawn on the curtain's scene (card 178). Outside the shell: its header and sidebar read the gateway, which answers nobody else.
import type { Schemas } from "~/utils/gateway.gen";

definePageMeta({ layout: "door" });
const { t } = useI18n();
useAppearance();   // the palette and the style remembered, as the shell would set them
const kept = useCurtain();   // the scene this browser kept, read only: a browser that never signed in has none, and sees the lake
const route = useRoute();
const tongue = useTongue();
const gateway = useGateway();
const { data: director, error: unread, refresh } = await useRead("director", () => gateway<Schemas["Director"]>("/api/director"));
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
const failField = ref<"key" | "login" | "name" | "password" | "">("");
const key = ref("");   // the link's, until a wrong one is dropped
const read = ref(false);   // the fragment is read in the browser: the form that founds is drawn after it, so that a key field is never drawn then withdrawn
const existed = ref(false);   // the first login was founded meanwhile (another tab): the door shows its note
const typed = ref("");   // the login typed on the form that found, kept for the door that replaces it
const founding = computed(() => director.value?.asks === "found" && !existed.value);
useHead({ title: () => (founding.value ? t("shell.found.tab") : t("shell.door.tab")) });

async function give(opening: Schemas["Opening"]) {
  sending.value = true;
  failure.value = "";
  try {
    await gateway("/api/director", { method: "POST", body: opening });
    await navigateTo(directorReturn(route.query.then), { replace: true });
  } catch (e) {
    failure.value = errorText(e, tongue.value);
  } finally {
    sending.value = false;
  }
}

const REFUSED = { LOGIN: ["login", "login"], NAME: ["name", "name"], PASSWORD: ["short", "password"] } as const;   // the gateway's code: the problem, the field
async function found(founding: Schemas["Founding"]) {
  sending.value = true;
  failure.value = "";
  failField.value = "";
  typed.value = founding.login;
  try {
    await gateway("/api/director/found", { method: "POST", body: { ...founding, key: founding.key || key.value } });
    await navigateTo(directorReturn(route.query.then), { replace: true });
  } catch (e) {
    const code = errorCode(e);
    if (code === "EXISTS" || code === "REVOKED") existed.value = true;
    else if (code === "WRONG_KEY") { key.value = ""; failField.value = "key"; failure.value = t("shell.found.wrongKey"); }
    else if (code in REFUSED) {
      const [problem, field] = REFUSED[code as keyof typeof REFUSED];
      failField.value = field;
      failure.value = foundingText(problem, tongue.value);
    } else failure.value = errorText(e, tongue.value);
  } finally {
    sending.value = false;
  }
}

onMounted(() => {
  key.value = directorKeyOf(window.location.hash);
  read.value = true;
  if (window.location.hash) history.replaceState(null, "", window.location.pathname + window.location.search);   // the key leaves the address bar
});
</script>

<template>
  <AppCurtain :state="curtain" :kept="kept" starting @retry="retry">
    <AppFound v-if="founding && read" :asks-key="!key" :fail-field="failField" :name="kept?.name" :version="kept?.version" :sending="sending" :failure="failure" @found="found" />
    <AppDoor v-else-if="!founding" :login="typed" :existed="existed" :name="kept?.name" :version="kept?.version" :sending="sending" :failure="failure" @give="give" />
  </AppCurtain>
</template>
