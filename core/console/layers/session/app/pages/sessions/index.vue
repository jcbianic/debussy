<script setup lang="ts">
// Orchestrateur : la vue d'ensemble des sessions. Chaque session avec ses caractéristiques, de quoi chercher, filtrer, en créer une.
// Elle seule parle aux composables de la brique ; les composants session/ ne font que montrer et émettre.
definePageMeta({ crumbs: [{ label: "Sessions" }] });
useHead({ title: "Sessions · Debussy" });

const { ready, listing, sessions, capacity, error } = useSessionList();
await ready;
const { query, status, showClosed, rows, narrowed, closedCount } = useSessionFilters(sessions);

const creation = useSessionCreation();
async function create() {
  const name = await creation.submit();
  if (name) await navigateTo(`/sessions/${encodeURIComponent(name)}`);
}

// PROTOTYPE, à jeter : quatre variantes de l'index (?variant=D|A|B|C ; sans paramètre, la page actuelle), sur des données fictives
// (?data=live pour les sessions réelles). Voir utils/sessions-prototype.ts et components/session/prototype/.
const VARIANTS = [{ id: "0", label: "Actuelle" }, { id: "D", label: "Sobre" }, { id: "A", label: "Arbre et facettes" }, { id: "B", label: "Groupes et aperçu" }, { id: "C", label: "Chronologie" }];
const route = useRoute();
const variant = computed(() => String(route.query.variant ?? "0"));
const dataMode = computed(() => (route.query.data === "live" ? "live" : "fake"));
const fake = fakeSessions();
const protoSessions = computed(() => (dataMode.value === "live" ? sessions.value ?? [] : fake));
const protoNow = computed(() => { void listing.value; return dataMode.value === "live" ? Date.now() : FAKE_NOW; });
const goVariant = (id: string) => navigateTo({ query: { ...route.query, variant: id === "0" ? undefined : id } }, { replace: true });
const goData = (mode: "fake" | "live") => navigateTo({ query: { ...route.query, data: mode === "live" ? "live" : undefined } }, { replace: true });
</script>

<template>
  <div class="page page--wide" :data-proto="variant !== '0' || undefined">
    <BasePageHeader>
      <template #title>Sessions</template>
      <template v-if="capacity && (variant === '0' || dataMode === 'live')" #meta><SessionCapacity :capacity="capacity" /></template>
      <template #actions>
        <SessionNew v-model:open="creation.open.value" v-model:form="creation.form.value" :busy="creation.busy.value" :error="creation.failure.value" :ready="creation.ready.value" @submit="create" />
      </template>
    </BasePageHeader>

    <BaseNotice v-if="error && (variant === '0' || dataMode === 'live')" tone="bad" icon="i-lucide-unplug">La passerelle ne répond pas.</BaseNotice>
    <template v-else-if="variant !== '0'">
      <SessionPrototypeVariantD v-if="variant === 'D'" :key="`D${dataMode}`" :sessions="protoSessions" :capacity="dataMode === 'live' ? capacity : undefined" :now="protoNow" />
      <SessionPrototypeVariantA v-else-if="variant === 'A'" :key="`A${dataMode}`" :sessions="protoSessions" :capacity="dataMode === 'live' ? capacity : undefined" :now="protoNow" />
      <SessionPrototypeVariantB v-else-if="variant === 'B'" :key="`B${dataMode}`" :sessions="protoSessions" :capacity="dataMode === 'live' ? capacity : undefined" :now="protoNow" />
      <SessionPrototypeVariantC v-else-if="variant === 'C'" :key="`C${dataMode}`" :sessions="protoSessions" :capacity="dataMode === 'live' ? capacity : undefined" :now="protoNow" />
    </template>
    <template v-else-if="listing">
      <SessionFilters v-model:query="query" v-model:status="status" v-model:show-closed="showClosed" :closed-count="closedCount" />
      <BaseEmpty v-if="!rows.length">{{ narrowed ? "Aucune session ne correspond." : "Aucune session ouverte." }}</BaseEmpty>
      <SessionTable v-else :sessions="rows" />
    </template>
    <BasePrototypeSwitcher :variants="VARIANTS" :current="variant" :data="variant === '0' ? undefined : dataMode" @go="goVariant" @data="goData" />
  </div>
</template>
