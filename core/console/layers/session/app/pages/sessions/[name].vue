<script setup lang="ts">
// Orchestrateur : le détail d'une session. La messagerie (les runs, ce qu'on leur a dit, leurs réponses et leurs outils), le champ pour
// écrire (même archivée, une session se réveille), et à droite le rail (les actes, l'environnement, les métriques, le résultat), un panneau
// ouvert depuis l'en-tête sur un écran étroit. Elle seule lit et agit ; les composants présentent.
definePageMeta({ crumbs: [{ label: "Sessions", to: "/sessions" }, { param: "name" }] });
const route = useRoute();
const key = computed(() => String(route.params.name));
const { ready, data, error, now, draft, failure, busy, live, chat, send, stop, archive } = useSession(key);
await ready;
const aside = useAsideDrawer(() => Boolean(data.value && chat.value));
useHead({ title: computed(() => `${key.value} · Debussy`) });
</script>

<template>
  <div class="page page--flush">
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Session introuvable : {{ key }}</BaseNotice>
    <BaseSplit v-else-if="data && chat" label="Session" :narrow="aside.narrow.value" :open="aside.open.value" @close="aside.open.value = false">
      <template #main>
        <BasePageHeader>
          <template #title>{{ data.session.name }}</template>
          <template #meta><SessionMeta :session="data.session" /></template>
          <template #actions><SessionStatus :status="data.session.status" /></template>
        </BasePageHeader>
        <SessionChat :chat="chat" :now="now">
          <template #footer>
            <SessionComposer v-model="draft" :live="live" :busy="busy" :failure="failure" @submit="send" />
          </template>
        </SessionChat>
      </template>
      <template #rail>
        <SessionRail :detail="data" :chat="chat" :now="now" :busy="busy" @stop="stop" @archive="archive" />
      </template>
    </BaseSplit>
  </div>
</template>
