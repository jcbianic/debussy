<script setup lang="ts">
// La barre latérale de la V2 (marque, repli, navigation), réduite à ce qui existe : la page Sessions.
const { collapsed, toggle } = useSidebar();
const nav = useNav();
const route = useRoute();
const { data } = useNuxtData<Listing>("sessions");
const running = computed(() => data.value?.capacity.running ?? 0);
const inSessions = computed(() => route.path === "/" || route.path.startsWith("/sessions"));
</script>

<template>
  <aside id="rail" class="rail" :data-collapsed="collapsed || undefined" :data-drawer="nav.open.value || undefined" :role="nav.narrow.value ? 'dialog' : undefined" :aria-modal="nav.narrow.value && nav.open.value ? 'true' : undefined" aria-label="Navigation">
    <div class="rail__brand">
      <NuxtLink to="/" class="rail__id" aria-label="Debussy, sessions">
        <span class="rail__logo"><img src="/debussy.svg" alt="" width="40" height="40"></span>
        <span v-if="!collapsed" class="rail__who"><b>Debussy</b><small>sessions</small></span>
      </NuxtLink>
      <button v-if="nav.narrow.value" type="button" class="rail__fold" aria-label="Fermer la navigation" @click="nav.open.value = false"><UIcon name="i-lucide-x" class="icon-l" /></button>
      <UTooltip v-else :text="collapsed ? 'Déplier la barre' : 'Replier la barre'" :content="{ side: 'right' }" :kbds="['meta', 'B']">
        <button type="button" class="rail__fold" :aria-label="collapsed ? 'Déplier la barre' : 'Replier la barre'" :aria-expanded="!collapsed" @click="toggle">
          <UIcon :name="collapsed ? 'i-lucide-panel-left-open' : 'i-lucide-panel-left-close'" class="icon-l" />
        </button>
      </UTooltip>
    </div>

    <nav class="rail__nav" aria-label="Sessions">
      <UTooltip text="Sessions" :content="{ side: 'right' }" :disabled="!collapsed">
        <NuxtLink to="/" class="rail__link" :aria-current="inSessions ? 'page' : undefined">
          <UIcon name="i-lucide-radar" class="icon-l" />
          <span v-if="!collapsed" class="rail__text"><b>Sessions</b><small>{{ running }} en cours</small></span>
          <span v-if="running" class="rail__badge"><span aria-hidden="true">{{ running }}</span><span class="sr-only">{{ running }} en cours</span></span>
        </NuxtLink>
      </UTooltip>
    </nav>
  </aside>
</template>
