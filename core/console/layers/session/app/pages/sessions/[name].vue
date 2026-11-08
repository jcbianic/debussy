<script setup lang="ts">
// Orchestrateur : le détail d'une session. La messagerie (les runs, ce qu'on leur a dit, leurs réponses et leurs outils), le champ pour
// écrire, et à droite le rail (les actes, l'environnement, les métriques, le résultat). Il seul lit et agit ; les composants présentent.
definePageMeta({ crumbs: [{ label: "Sessions", to: "/sessions" }, { param: "name" }] });
const route = useRoute();
const key = computed(() => String(route.params.name));
const { ready, data, error, now, draft, failure, busy, live, chat, send, stop, close } = useSession(key);
await ready;
useHead({ title: computed(() => `${key.value} · Debussy`) });
</script>

<template>
  <div class="page page--wide page--flush">
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Session introuvable : {{ key }}</BaseNotice>
    <BaseSplit v-else-if="data && chat" label="Session">
      <template #main>
        <BasePageHeader>
          <template #title>{{ data.session.name }}</template>
          <template #meta><SessionMeta :session="data.session" /></template>
          <template #actions><SessionStatus :status="data.session.status" /></template>
        </BasePageHeader>
        <SessionChat :chat="chat" :now="now">
          <template #footer>
            <SessionComposer v-if="!data.session.closed" v-model="draft" :live="live" :busy="busy" :failure="failure" @submit="send" />
          </template>
        </SessionChat>
      </template>
      <template #rail>
        <SessionRail :session="data.session" :chat="chat" :now="now" :busy="busy" @stop="stop" @close="close" />
      </template>
    </BaseSplit>
  </div>
</template>
