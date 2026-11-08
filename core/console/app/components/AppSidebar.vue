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
    <div class="brand">
      <NuxtLink to="/" class="id" aria-label="Debussy, sessions">
        <span class="logo"><img src="/debussy.svg" alt="" width="40" height="40"></span>
        <span v-if="!collapsed" class="who"><b>Debussy</b><small>le Guildery</small></span>
      </NuxtLink>
      <button v-if="nav.narrow.value" type="button" class="fold" aria-label="Fermer la navigation" @click="nav.open.value = false"><UIcon name="i-lucide-x" class="size-[18px]" /></button>
      <UTooltip v-else :text="collapsed ? 'Déplier la barre' : 'Replier la barre'" :content="{ side: 'right' }" :kbds="['meta', 'B']">
        <button type="button" class="fold" :aria-label="collapsed ? 'Déplier la barre' : 'Replier la barre'" :aria-expanded="!collapsed" @click="toggle">
          <UIcon :name="collapsed ? 'i-lucide-panel-left-open' : 'i-lucide-panel-left-close'" class="size-[18px]" />
        </button>
      </UTooltip>
    </div>

    <nav class="group" aria-label="Sessions">
      <UTooltip text="Sessions" :content="{ side: 'right' }" :disabled="!collapsed">
        <NuxtLink to="/" class="link" :aria-current="inSessions ? 'page' : undefined">
          <UIcon name="i-lucide-radar" class="size-[18px] ico" />
          <span v-if="!collapsed" class="txt"><b>Sessions</b><small class="run">{{ running }} en cours</small></span>
          <span v-if="running" class="badge"><span aria-hidden="true">{{ running }}</span><span class="sr-only">{{ running }} en cours</span></span>
        </NuxtLink>
      </UTooltip>
    </nav>
  </aside>
</template>

<style scoped>
.rail { position: sticky; top: 0; height: 100dvh; display: flex; flex-direction: column; gap: 6px; padding: 14px 10px 10px; background: var(--sk-rail-bg); color: var(--sk-rail-ink); border-right: 1px solid var(--sk-rail-line); overflow-y: auto; overflow-x: hidden; }
.rail :focus-visible { outline-color: var(--sk-rail-ink); }
.brand { display: flex; align-items: center; justify-content: space-between; gap: 6px; padding: 0 0 8px; }
[data-collapsed] .brand { flex-direction: column; gap: 8px; }
.id { display: flex; align-items: center; gap: 11px; min-width: 0; color: var(--sk-rail-ink); text-decoration: none; }
.logo { flex: none; display: grid; place-items: center; width: 42px; height: 42px; border-radius: calc(var(--sk-radius) * 1.6); background: var(--sk-logo-tile); box-shadow: 0 0 0 1px rgb(255 255 255 / .1); }
.logo img { width: 34px; height: 34px; object-fit: contain; }
.who { display: flex; flex-direction: column; line-height: 1.15; min-width: 0; }
.who b { font: var(--sk-title-weight) 17px/1.1 var(--sk-font-display); letter-spacing: .14em; text-transform: uppercase; }
.who small { margin-top: 3px; font: 11px var(--sk-font-mono); color: var(--sk-rail-ink2); letter-spacing: .04em; }
.fold { flex: none; display: grid; place-items: center; width: 32px; height: 32px; border: 0; border-radius: var(--sk-radius); background: none; color: var(--sk-rail-ink2); cursor: pointer; }
.fold:hover { background: var(--sk-rail-on); color: var(--sk-rail-ink); }
.group { display: flex; flex-direction: column; gap: 1px; margin-top: 4px; }
.link { display: flex; align-items: center; gap: 11px; padding: 8px 10px; border-radius: var(--sk-radius); color: var(--sk-rail-ink2); text-decoration: none; position: relative; }
[data-collapsed] .link { justify-content: center; padding: 9px 0; }
.link:hover { background: var(--sk-rail-on); color: var(--sk-rail-ink); }
.link[aria-current] { background: var(--sk-rail-on); color: var(--sk-rail-ink); }
.txt { display: flex; flex-direction: column; line-height: 1.2; min-width: 0; }
.txt b { font-weight: 500; font-size: 14px; } .link[aria-current] .txt b { font-weight: 600; }
.txt small { font-size: 12px; } .run { color: var(--sk-rail-ink2); }
.badge { margin-left: auto; min-width: 20px; padding: 1px 6px; text-align: center; border-radius: 99px; font: 600 11px/18px var(--sk-font-mono); background: var(--sk-rail-ink); color: var(--sk-rail-bg); }
[data-collapsed] .badge { position: absolute; top: 2px; right: 6px; margin: 0; min-width: 16px; padding: 0 4px; font-size: 10px; line-height: 16px; }
</style>
