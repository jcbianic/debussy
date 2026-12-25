<script setup lang="ts">
// `evolution`: what the board's evolution offers and its open requests (card 669), given by `BoardEvolveRegion`; without it the menu has neither.
type Evolution = { requests: { id: number; title: string; state_label: string }[]; ended?: number };
const props = withDefaults(defineProps<{ configurable: boolean; removable?: boolean; editable?: boolean; to: string; withTeam?: boolean; armText?: string; evolution?: Evolution }>(), { editable: true, armText: "", evolution: undefined });
const emit = defineEmits<{ edit: []; copy: []; remove: []; team: []; arm: []; opened: [open: boolean]; evolve: [what: "ask" | "learn"] }>();
const { t } = useI18n();
const open = ref(false);
const root = ref<HTMLElement>();
const items = () => [...(root.value?.querySelectorAll<HTMLElement>("[role=menuitem]") ?? [])];
const menu = ref<HTMLElement>();
const shift = ref(0);
/** The menu hangs from the right of its button: with the requests it is wide enough to leave a narrow screen by the left, and is moved back. */
const place = async () => {
  shift.value = 0;
  await nextTick();
  shift.value = Math.max(0, 12 - (menu.value?.getBoundingClientRect().left ?? 12));
};
watch(open, (is) => emit("opened", is));
watch([open, () => props.evolution?.requests.length], () => { if (open.value && props.evolution) void place(); });
const trigger = () => root.value?.querySelector<HTMLElement>("[data-test=board-more]");
const show = async (last = false) => { open.value = true; await nextTick(); (last ? items().at(-1) : items()[0])?.focus(); };
const hide = (back = false) => { open.value = false; if (back) trigger()?.focus(); };
const toggle = () => (open.value ? hide() : void show());
const onTrigger = (e: KeyboardEvent) => {
  if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
  e.preventDefault();
  void show(e.key === "ArrowUp");
};
const onMenu = (e: KeyboardEvent) => {
  const all = items();
  const at = all.indexOf(document.activeElement as HTMLElement);
  const go = (i: number) => { e.preventDefault(); all[(i + all.length) % all.length]?.focus(); };
  if (e.key === "ArrowDown") go(at + 1);
  else if (e.key === "ArrowUp") go(at - 1);
  else if (e.key === "Home") go(0);
  else if (e.key === "End") go(-1);
  else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); hide(true); }
};
const leave = (e: FocusEvent) => { if (open.value && !root.value?.contains(e.relatedTarget as Node | null)) hide(); };
const away = (e: PointerEvent) => { if (open.value && !root.value?.contains(e.target as Node)) hide(); };
onMounted(() => document.addEventListener("pointerdown", away));
onBeforeUnmount(() => document.removeEventListener("pointerdown", away));
const edit = () => { hide(true); emit("edit"); };
const copy = () => { hide(true); emit("copy"); };
const remove = () => { hide(true); emit("remove"); };
const team = () => { hide(true); emit("team"); };
const arm = () => { hide(true); emit("arm"); };
const ask = () => { hide(true); emit("evolve", "ask"); };
// `aria-disabled`, not `disabled`: the keyboard still reaches the entry and reads why.
const learn = () => { if (props.evolution?.ended === 0) return; hide(true); emit("evolve", "learn"); };
</script>

<template>
  <span ref="root" class="board-more" @focusout="leave">
    <UButton icon="i-lucide-ellipsis" color="neutral" :variant="editable ? 'outline' : 'ghost'" :size="editable ? undefined : 'xs'" :aria-label="t('board.more.label')" :title="t('board.more.title')" aria-haspopup="menu" :aria-expanded="open" data-test="board-more" @click="toggle" @keydown="onTrigger" />
    <div v-if="open" ref="menu" class="board-more__menu" :data-wide="evolution ? '' : undefined" :style="shift ? { right: `${-shift}px` } : undefined" tabindex="-1" role="menu" :aria-label="t('board.more.menu')" data-test="board-more-menu" @keydown="onMenu">
      <button v-if="armText" type="button" role="menuitem" tabindex="-1" data-test="board-arm-open" @click="arm"><UIcon name="i-lucide-git-pull-request-arrow" class="icon-m" />{{ armText }}</button>
      <button v-if="withTeam" type="button" role="menuitem" tabindex="-1" data-test="board-team-open" @click="team"><UIcon name="i-lucide-users" class="icon-m" />{{ t('board.more.team') }}</button>
      <button v-if="editable" type="button" role="menuitem" tabindex="-1" data-test="board-edit-open" @click="edit"><UIcon name="i-lucide-pencil" class="icon-m" />{{ t('board.more.edit') }}</button>
      <button type="button" role="menuitem" tabindex="-1" data-test="board-copy-id" @click="copy"><UIcon name="i-lucide-copy" class="icon-m" />{{ t('board.more.copyId') }}</button>
      <NuxtLink v-if="configurable" :to="to" role="menuitem" tabindex="-1" data-test="board-configure" @click="hide()"><UIcon name="i-lucide-settings-2" class="icon-m" />{{ t('board.more.configure') }}</NuxtLink>
      <template v-if="evolution">
        <div class="board-more__group" role="group" :aria-label="t('board.evolve.group')">
          <button type="button" role="menuitem" tabindex="-1" data-test="board-evolve-ask" @click="ask"><UIcon name="i-lucide-sprout" class="icon-m" />{{ t('shell.evolution.title') }}</button>
          <button type="button" role="menuitem" tabindex="-1" data-test="board-evolve-learn" :aria-disabled="evolution.ended === 0 ? 'true' : undefined" @click="learn">
            <UIcon name="i-lucide-sparkles" class="icon-m" /><span>{{ t('board.evolve.learn') }} <small v-if="evolution.ended === 0">{{ t('board.evolve.nothing') }}</small></span>
          </button>
        </div>
        <div v-if="evolution.requests.length" class="board-more__group" role="group" :aria-label="t('board.evolve.requests')" data-test="board-requests">
          <p>{{ t('board.evolve.requests') }} <b class="num">{{ evolution.requests.length }}</b></p>
          <div class="board-more__requests">
            <NuxtLink v-for="c in evolution.requests" :key="c.id" :to="cardPath(c)" role="menuitem" tabindex="-1" class="board-more__request" :title="c.title" @click="hide()">
              <span class="board-more__number num">{{ c.id }}</span> <span class="board-more__title">{{ c.title }}</span> <small>{{ c.state_label }}</small>
            </NuxtLink>
          </div>
        </div>
      </template>
      <button v-if="removable" type="button" role="menuitem" tabindex="-1" data-danger data-test="board-remove-open" @click="remove"><UIcon name="i-lucide-trash-2" class="icon-m" />{{ t('board.more.remove') }}</button>
    </div>
  </span>
</template>
