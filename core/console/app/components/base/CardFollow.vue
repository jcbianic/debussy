<script setup lang="ts">
import type { FollowedCard } from "../../utils/tile";

// The cards a tile's card follows (card 640): a line under its title, an icon among the signals of a folded tile, the others behind "+n".
const props = defineProps<{ follows: readonly FollowedCard[]; folded: boolean }>();
const follow = inject(TILE_FOLLOW, undefined);
const { t } = useI18n();
const tongue = useTongue();
const said = computed(() => (props.follows.length ? tileFollow(props.follows, tongue.value) : null));
const icon = (f: FollowedCard) => (f.lost ? "i-lucide-circle-x" : "i-lucide-link-2");
</script>

<template>
  <component :is="folded ? 'span' : 'p'" v-if="follow && said" :class="folded ? 'cardtile__follow-pip' : 'cardtile__follow'">
    <span>
      <NuxtLink :to="follow.to(said.lead)" class="cardtile__follow-to num" :title="said.tip" :aria-label="said.say(said.lead)">
        <span :data-lost="said.lead.lost || undefined"><UIcon :name="icon(said.lead)" class="icon-s" /></span>
        <span v-if="!folded" class="cardtile__follow-word">{{ t('shell.tile.follow.word') }}</span>
        <b :data-lost="(folded && said.lead.lost) || undefined">{{ said.lead.id }}</b>
        <span v-if="!folded" class="cardtile__follow-state" :data-lost="said.lead.lost || undefined">· {{ said.state(said.lead) }}</span>
      </NuxtLink>
      <UPopover v-if="said.more">
        <button type="button" class="cardtile__more num" :aria-label="said.seeAll">{{ t('shell.tile.more', { n: said.more }) }}</button>
        <template #content>
          <div class="followlist">
            <p>{{ said.head }}</p>
            <NuxtLink v-for="f in follows" :key="f.id" :to="follow.to(f)" :data-lost="f.lost || undefined" :title="f.title" :aria-label="said.say(f)">
              <UIcon :name="icon(f)" class="icon-s" /><b class="num">{{ f.id }}</b><span class="followlist__title">{{ f.title }}</span><small>{{ said.state(f) }}</small>
            </NuxtLink>
          </div>
        </template>
      </UPopover>
    </span>
  </component>
</template>
