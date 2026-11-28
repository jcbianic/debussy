<script setup lang="ts">
// The instance's catalogue of avatars (ADR 0088): each image a source offers or the instance has pulled, the instance's when pulled and the
// source's while offered, with its state, its source and a mark when its source holds another image (the choice, replace or keep, is in the
// tab Updates). One a source offers is pulled from here. Presenter: the page acts (useLibrary).
import type { AvatarView } from "../../utils/library";
import LibraryAvatarTile from "./LibraryAvatarTile.vue";

const props = defineProps<{ avatars: AvatarView[]; busy?: boolean }>();
defineEmits<{ pull: [name: string]; "pull-collection": [collection: string]; source: [source: string] }>();
const { t } = useI18n();

// A collection is a sub-folder of the source's avatars/ (ADR 0088 D1): its avatars together, the named ones in the order they come, those of
// none apart. The first level is a tile per collection (its name, its count, a preview of its first portraits); opening one lists its
// avatars. `lacking` is what pulling the collection would add: the ones the instance does not have yet. The opened one is local state.
const PREVIEW = 4;
const collections = computed(() => {
  const by = new Map<string, AvatarView[]>();
  for (const a of props.avatars) if (a.collection) by.set(a.collection, [...(by.get(a.collection) ?? []), a]);
  return [...by].map(([collection, members]) => ({
    collection, members, preview: members.slice(0, PREVIEW), lacking: members.filter((a) => a.state === "offered").length,
  }));
});
const loose = computed(() => props.avatars.filter((a) => !a.collection));
const open = ref("");
const opened = computed(() => collections.value.find((c) => c.collection === open.value));
</script>

<template>
  <section class="skills-section" data-test="library-avatars">
    <template v-if="opened">
      <header class="library-collection__head" data-test="library-collection-open">
        <nav class="library-collection__crumb" :aria-label="t('agent.libraryAvatars.crumb')">
          <UButton size="xs" variant="ghost" icon="i-lucide-arrow-left" :label="t('agent.libraryAvatars.collections')" data-test="library-collection-back" @click="open = ''" />
          <h3 class="library-collection__title" data-test="library-collection-title">{{ opened.collection }}</h3>
        </nav>
        <span v-if="!opened.lacking" class="skills-row__meta" data-test="library-collection-why">{{ t("agent.libraryAvatars.allPulled") }}</span>
        <UButton size="xs" icon="i-lucide-download" :label="t('agent.libraryAvatars.pullCollection', { n: opened.lacking })" :disabled="busy || !opened.lacking" data-test="library-collection-pull" @click="$emit('pull-collection', opened.collection)" />
      </header>
      <ul class="library-avatars" role="list">
        <LibraryAvatarTile v-for="a in opened.members" :key="a.name" :avatar="a" :busy="busy" @pull="$emit('pull', $event)" @source="$emit('source', $event)" />
      </ul>
    </template>
    <template v-else>
      <ul v-if="collections.length" class="library-avatars library-collections" role="list">
        <li v-for="c in collections" :key="c.collection" class="library-collection" data-test="library-collection">
          <button type="button" class="library-collection__open" :aria-label="t('agent.libraryAvatars.open', { name: c.collection })" data-test="library-collection-enter" @click="open = c.collection">
            <span class="library-collection__stack" data-test="library-collection-preview">
              <img v-for="a in c.preview" :key="a.name" :src="avatarImage(a)" :alt="a.name" class="library-collection__thumb" loading="lazy">
            </span>
            <b class="library-collection__title" data-test="library-collection-title">{{ c.collection }}</b>
            <span class="skills-row__meta" data-test="library-collection-count">{{ t("agent.libraryAvatars.count", c.members.length) }}</span>
          </button>
          <span v-if="!c.lacking" class="skills-row__meta" data-test="library-collection-why">{{ t("agent.libraryAvatars.allPulled") }}</span>
          <UButton size="xs" icon="i-lucide-download" :label="t('agent.libraryAvatars.pullCollection', { n: c.lacking })" :disabled="busy || !c.lacking" data-test="library-collection-pull" @click="$emit('pull-collection', c.collection)" />
        </li>
      </ul>
      <template v-if="loose.length">
        <h3 v-if="collections.length" class="library-collection__title library-collection__loose" data-test="library-loose-title">{{ t("agent.libraryAvatars.loose") }}</h3>
        <ul class="library-avatars" role="list" data-test="library-loose">
          <LibraryAvatarTile v-for="a in loose" :key="a.name" :avatar="a" :busy="busy" @pull="$emit('pull', $event)" @source="$emit('source', $event)" />
        </ul>
      </template>
    </template>
    <BaseEmpty v-if="!avatars.length">{{ t("agent.libraryAvatars.none") }}</BaseEmpty>
  </section>
</template>
