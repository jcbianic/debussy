<script setup lang="ts">
// What a card holds: its pull requests with their state, and each type of artifact deposited with its last version and when; a click
// opens the type's tab. Presenter: the groups and the links' states are read by the page.
import type { CardGroup, CardLinkState } from "../../utils/cards";
const { shortTime } = useFormat();
const { t } = useI18n();
const tongue = useTongue();

const props = defineProps<{ groups: readonly CardGroup[]; links: Readonly<Record<number, CardLinkState>> }>();
const emit = defineEmits<{ open: [tab: string] }>();
const pulls = computed(() => cardPulls(props.groups, props.links));
const held = computed(() => cardRailArtifacts(props.groups));
</script>

<template>
  <ul v-if="pulls.length || held.length" class="rail-list" data-test="rail-artifacts">
    <li v-for="p in pulls" :key="p.id" data-test="rail-pull">
      <UIcon name="i-lucide-git-pull-request" class="icon-s" />
      <a :href="p.url" target="_blank" rel="noopener noreferrer">{{ p.title }}</a>
      <BasePill v-if="cardLinkState(p.state, tongue)" :tone="cardLinkState(p.state, tongue)!.tone" outline>{{ cardLinkState(p.state, tongue)!.label }}</BasePill>
    </li>
    <li v-for="a in held" :key="a.type" data-test="rail-artifact">
      <UIcon name="i-lucide-file-text" class="icon-s" />
      <button type="button" class="rail-list__open" @click="emit('open', a.type)">{{ a.label }}</button>
      <small class="num">{{ `v${a.version}` }}<template v-if="a.at"> · {{ shortTime(a.at) }}</template></small>
    </li>
  </ul>
  <p v-else class="rail-note" data-test="rail-no-artifact">{{ t("card.rail.nothingHeld") }}</p>
</template>
