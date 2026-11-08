<script setup lang="ts">
// Orchestrateur : le détail d'une session. La messagerie (les runs, ce qu'on leur a dit, leurs réponses et leurs outils), le champ pour
// écrire (même archivée, une session se réveille), et le rail (les actes, l'environnement, les métriques, le résultat), dans le cadre de
// page (AppPage). Elle seule lit et agit ; les composants présentent.
definePageMeta({ crumbs: [{ label: "Sessions", to: "/sessions" }, { param: "name" }] });
const route = useRoute();
const key = computed(() => String(route.params.name));
const { ready, data, error, now, draft, failure, busy, live, chat, send, stop, archive } = useSession(key);
await ready;
useHead({ title: computed(() => `${key.value} · Debussy`) });
</script>

<template>
  <AppPage v-if="data && chat" rail-label="Session">
    <template #title>{{ data.session.name }}</template>
    <template #meta><SessionMeta :session="data.session" /></template>
    <template #actions><SessionStatus :status="data.session.status" /></template>
    <SessionChat :chat="chat" :now="now">
      <template #footer>
        <SessionComposer v-model="draft" :live="live" :busy="busy" :failure="failure" @submit="send" />
      </template>
    </SessionChat>
    <template #rail>
      <SessionRail :detail="data" :chat="chat" :now="now" :busy="busy" @stop="stop" @archive="archive" />
    </template>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Session introuvable : {{ key }}</BaseNotice>
  </AppPage>
</template>
