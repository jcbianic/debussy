<script setup lang="ts">
// Orchestrateur : le détail d'une session. L'échange (messages et résultats des runs), les derniers pas, un message à envoyer (même
// archivée, une session se réveille), l'arrêt du run, l'archivage.
definePageMeta({ crumbs: [{ label: "Sessions", to: "/sessions" }, { param: "name" }] });
const route = useRoute();
const key = computed(() => String(route.params.name));
const { ready, data, error, draft, failure, busy, live, thread, send, stop, archive } = useSession(key);
await ready;
useHead({ title: computed(() => `${key.value} · Debussy`) });
</script>

<template>
  <div class="page">
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">Session introuvable : {{ key }}</BaseNotice>
    <template v-else-if="data">
      <BasePageHeader>
        <template #title>{{ data.session.name }}</template>
        <template #meta><SessionMeta :session="data.session" /></template>
        <template #actions><SessionActions :session="data.session" :busy="busy" @stop="stop" @archive="archive" /></template>
      </BasePageHeader>

      <SessionThread :entries="thread" />
      <SessionSteps :steps="data.steps" />
      <SessionComposer v-model="draft" :live="live" :busy="busy" :failure="failure" @submit="send" />
    </template>
  </div>
</template>
