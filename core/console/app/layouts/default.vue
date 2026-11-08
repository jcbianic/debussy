<script setup lang="ts">
// La racine de composition du front : la seule partie de la coque qui connaît les briques. Elle compose leur navigation, résout les
// miettes que la page déclare (definePageMeta({ crumbs })), tient l'état de la coque (repli, tiroir, skin et mode, panneau du rail) et le passe en props.
// Ajouter une brique : sa couche dans layers/, et son entrée de navigation ci-dessous. Ses pages se dessinent dans AppPage. L'instance
// (ADR 0015) a la sienne, en dernier.
const bricks = [useSessionNav(), useBoardNav(), useCardNav(), useInstanceNav()];
const nav = computed(() => bricks.map((b) => unref(b)));

const route = useRoute();
const crumbs = computed(() => resolveCrumbs(route.meta.crumbs, route.params));

const { skin, skins } = useSkin();
const { mode, modes } = useMode();
const { collapsed, toggle } = useSidebar();
const drawer = useNavDrawer();
const aside = useAsideDrawer();
const { about, update } = useInstance();   // la pastille de l'en-tête (Debussy en retard, que la passerelle a vu seule) et la marque
const tag = computed(() => instanceTag(about.value));   // une instance de dev : sur la marque, et devant le titre de l'onglet
useHead({ titleTemplate: (title) => (tag.value && title ? `[${tag.value}] ${title}` : title ?? "") });
</script>

<template>
  <div class="shell" :data-collapsed="collapsed || undefined">
    <a href="#main" class="shell__skip">Aller au contenu</a>
    <AppSidebar :items="nav" :path="route.path" :collapsed="collapsed" :narrow="drawer.narrow.value" :open="drawer.open.value" :tag="tag"
                @toggle="toggle" @close="drawer.open.value = false">
      <template #foot>
        <AppAppearance v-model:skin="skin" v-model:mode="mode" :skins="skins" :modes="modes" :collapsed="collapsed && !drawer.narrow.value" />
      </template>
    </AppSidebar>
    <div v-if="drawer.open.value" class="shell__scrim" aria-hidden="true" @click="drawer.open.value = false" />
    <div class="shell__col" :inert="drawer.open.value || undefined">
      <AppHeader :crumbs="crumbs" :narrow="drawer.narrow.value" :open="drawer.open.value" :aside="aside.owner.value !== 0 && aside.narrow.value" :aside-open="aside.open.value"
                 @open="drawer.open.value = true" @aside="aside.open.value = true">
        <template #tools>
          <InstanceUpdatePill :update="update" />
        </template>
      </AppHeader>
      <main id="main" class="shell__main"><slot /></main>
    </div>
  </div>
</template>
