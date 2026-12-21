<script setup lang="ts">
// the count and the button speak of the whole collection (`whole`), the filter showing only some of it
import type { AvatarView } from "../../utils/library";
import LibraryAvatarTile from "./LibraryAvatarTile.vue";

const props = defineProps<{ avatars: AvatarView[]; whole?: AvatarView[]; busy?: boolean }>();
defineEmits<{ pull: [name: string]; "pull-collection": [collection: string] }>();
const { t } = useI18n();

const groups = computed(() => {
  const all = props.whole ?? props.avatars;
  const by = new Map<string, AvatarView[]>();
  for (const a of props.avatars) if (a.collection) by.set(a.collection, [...(by.get(a.collection) ?? []), a]);
  return [...by].map(([collection, members]) => {
    const total = all.filter((a) => a.collection === collection);
    return { collection, members, total: total.length, lacking: total.filter((a) => a.state === "offered").length };
  });
});
const loose = computed(() => props.avatars.filter((a) => !a.collection));
</script>

<template>
  <section class="skills-section" data-test="library-avatars">
    <BaseFold v-for="g in groups" :key="g.collection" name="library-group" class="library-group" :title="g.collection" icon="i-lucide-folder" data-test="library-group">
      <template #meta><span>{{ t("agent.libraryAvatars.count", g.total) }}</span></template>
      <template #actions>
        <UButton size="xs" icon="i-lucide-download" :label="t('agent.libraryAvatars.pullCollection', { n: g.lacking })" :disabled="busy || !g.lacking" data-test="library-collection-pull" @click="$emit('pull-collection', g.collection)" />
      </template>
      <ul class="library-avatars" role="list">
        <LibraryAvatarTile v-for="a in g.members" :key="a.name" :avatar="a" :busy="busy" @pull="$emit('pull', $event)" />
      </ul>
    </BaseFold>
    <BaseFold v-if="loose.length && groups.length" name="library-group" class="library-group" :title="t('agent.libraryAvatars.loose')" icon="i-lucide-image" data-test="library-group">
      <template #meta><span>{{ t("agent.libraryAvatars.count", loose.length) }}</span></template>
      <ul class="library-avatars" role="list" data-test="library-loose">
        <LibraryAvatarTile v-for="a in loose" :key="a.name" :avatar="a" :busy="busy" @pull="$emit('pull', $event)" />
      </ul>
    </BaseFold>
    <ul v-else-if="loose.length" class="library-avatars" role="list" data-test="library-loose">
      <LibraryAvatarTile v-for="a in loose" :key="a.name" :avatar="a" :busy="busy" @pull="$emit('pull', $event)" />
    </ul>
    <BaseEmpty v-if="!avatars.length">{{ t("agent.libraryAvatars.none") }}</BaseEmpty>
  </section>
</template>
