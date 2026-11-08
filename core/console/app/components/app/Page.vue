<script setup lang="ts">
// Le cadre de toute page, la grammaire commune des briques : la page remplit des slots, la coque fait le reste. `title`, `meta` et
// `actions` font l'en-tête ; le slot par défaut, le contenu, sur toute la largeur de la colonne. `rail`, s'il est donné : un rail à droite
// qui part tout en haut, et sous 1100 px un panneau qui glisse depuis la droite, ouvert par le bouton de l'en-tête et fermé par sa croix,
// le voile, Échap ou une navigation. `railLabel` nomme le rail et titre le panneau. La page n'a rien à câbler : le cadre déclare son rail
// à la coque (useAsideClaim), le layout en tient le comportement (useAsideDrawer). Le rail est là ou non dès la création du cadre.
withDefaults(defineProps<{ railLabel?: string }>(), { railLabel: "Détails" });
const aside = useSlots().rail ? useAsideClaim() : null;
</script>

<template>
  <div class="page" :data-rail="aside ? '' : undefined">
    <div class="page__main" :inert="aside?.open.value || undefined">
      <BasePageHeader v-if="$slots.title">
        <template #title><slot name="title" /></template>
        <template #meta><slot name="meta" /></template>
        <template #actions><slot name="actions" /></template>
      </BasePageHeader>
      <slot />
    </div>
    <template v-if="aside">
      <div v-if="aside.open.value" class="page__scrim" aria-hidden="true" @click="aside.open.value = false" />
      <aside id="page-rail" class="page__rail" :data-drawer="aside.open.value || undefined" :role="aside.narrow.value ? 'dialog' : undefined"
             :aria-modal="aside.narrow.value && aside.open.value ? 'true' : undefined" :aria-label="railLabel" data-test="page-rail">
        <div v-if="aside.narrow.value" class="page__rail-head">
          <b>{{ railLabel }}</b>
          <button type="button" class="page__close" aria-label="Fermer le panneau" @click="aside.open.value = false"><UIcon name="i-lucide-x" class="icon-l" /></button>
        </div>
        <slot name="rail" />
      </aside>
    </template>
  </div>
</template>
