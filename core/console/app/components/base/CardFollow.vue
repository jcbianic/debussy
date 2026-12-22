<script setup lang="ts">
import type { FollowedCard } from "../../utils/tile";

// The cards a tile's card follows (card 640): a line under its title, an icon among the signals of a folded tile, the others behind "+n".
const props = defineProps<{ follows: readonly FollowedCard[]; folded: boolean }>();
const follow = inject(TILE_FOLLOW, undefined);
const { t } = useI18n();
const tongue = useTongue();
const said = computed(() => (props.follows.length ? tileFollow(props.follows, tongue.value) : null));
const icon = (f: FollowedCard) => (f.lost ? "i-lucide-circle-x" : "i-lucide-link-2");
const away = (f: FollowedCard) => !follow!.shown(f.id);
const label = (f: FollowedCard) => (away(f) ? `${said.value!.say(f)}. ${t("shell.tile.follow.openPage")}` : said.value!.say(f));
const tip = computed(() => (said.value && follow && away(said.value.lead) ? `${said.value.tip}\n${t("shell.tile.follow.openPage")}` : said.value?.tip));
// A plain click on a card drawn on the page spots it, and holds the link back (caught before it, `.capture`); any other is the browser's.
const open = ref(false);
let chosen = false;   // an entry of the list was: it closes without taking the focus back to « +2 », the card takes it
const listed = { onCloseAutoFocus: (e: Event) => { if (chosen) e.preventDefault(); chosen = false; } };
const go = (e: MouseEvent, f: FollowedCard) => {
  if (away(f) || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  e.preventDefault();
  chosen = open.value;
  open.value = false;
  follow!.spot(f.id);
};
</script>

<template>
  <component :is="folded ? 'span' : 'p'" v-if="follow && said" :class="folded ? 'cardtile__follow-pip' : 'cardtile__follow'">
    <span>
      <NuxtLink :to="follow.to(said.lead)" class="cardtile__follow-to num" :title="tip" :aria-label="folded ? tip : label(said.lead)" @click.capture="go($event, said.lead)">
        <span :data-lost="said.lead.lost || undefined"><UIcon :name="icon(said.lead)" class="icon-s" /></span>
        <span v-if="!folded" class="cardtile__follow-word">{{ t('shell.tile.follow.word') }}</span>
        <b :data-lost="(folded && said.lead.lost) || undefined">{{ said.lead.id }}</b>
        <span v-if="!folded" class="cardtile__follow-state" :data-lost="said.lead.lost || undefined">· {{ said.state(said.lead) }}</span>
        <UIcon v-if="away(said.lead)" name="i-lucide-arrow-up-right" class="icon-s" />
      </NuxtLink>
      <UPopover v-if="said.more" v-model:open="open" :content="listed">
        <button type="button" class="cardtile__more num" :aria-label="said.seeAll">{{ t('shell.tile.more', { n: said.more }) }}</button>
        <template #content>
          <div class="followlist">
            <p>{{ said.head }}</p>
            <NuxtLink v-for="f in follows" :key="f.id" :to="follow.to(f)" :data-lost="f.lost || undefined" :title="f.title" :aria-label="label(f)" @click.capture="go($event, f)">
              <UIcon :name="icon(f)" class="icon-s" /><b class="num">{{ f.id }}</b><span class="followlist__title">{{ f.title }}</span><small>{{ said.state(f) }}<UIcon v-if="away(f)" name="i-lucide-arrow-up-right" class="icon-s" /></small>
            </NuxtLink>
          </div>
        </template>
      </UPopover>
    </span>
  </component>
</template>
