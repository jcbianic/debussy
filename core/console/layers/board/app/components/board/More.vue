<script setup lang="ts">
// A board's rare actions behind one « ⋯ » button, in a menu: Modifier (emits, unless `editable` is off, the page opens the dialog), Copier l'id (emits `copy`, the page copies it), Configurer (a link, none for a
// post's board) and, last and as a danger, Supprimer (emits, the page opens the confirmation; none for a post's board). Enter, Space or ↓ opens it on its first item, ↑ on its last; ↑ ↓ Home End walk it, Escape closes it and gives the focus back,
// and so does leaving it (Tab, a click elsewhere). Presenter. Without Modifier (a list, a header that edits nothing) the button is discreet: ghost, small.
withDefaults(defineProps<{ configurable: boolean; removable?: boolean; editable?: boolean; to: string }>(), { editable: true });
const emit = defineEmits<{ edit: []; copy: []; remove: [] }>();
const { t } = useI18n();
const open = ref(false);
const root = ref<HTMLElement>();
const items = () => [...(root.value?.querySelectorAll<HTMLElement>("[role=menuitem]") ?? [])];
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
</script>

<template>
  <span ref="root" class="board-more" @focusout="leave">
    <UButton icon="i-lucide-ellipsis" color="neutral" :variant="editable ? 'outline' : 'ghost'" :size="editable ? undefined : 'xs'" :aria-label="t('board.more.label')" :title="t('board.more.title')" aria-haspopup="menu" :aria-expanded="open" data-test="board-more" @click="toggle" @keydown="onTrigger" />
    <div v-if="open" class="board-more__menu" role="menu" :aria-label="t('board.more.menu')" data-test="board-more-menu" @keydown="onMenu">
      <button v-if="editable" type="button" role="menuitem" tabindex="-1" data-test="board-edit-open" @click="edit"><UIcon name="i-lucide-pencil" class="icon-m" />{{ t('board.more.edit') }}</button>
      <button type="button" role="menuitem" tabindex="-1" data-test="board-copy-id" @click="copy"><UIcon name="i-lucide-copy" class="icon-m" />{{ t('board.more.copyId') }}</button>
      <NuxtLink v-if="configurable" :to="to" role="menuitem" tabindex="-1" data-test="board-configure" @click="hide()"><UIcon name="i-lucide-settings-2" class="icon-m" />{{ t('board.more.configure') }}</NuxtLink>
      <button v-if="removable" type="button" role="menuitem" tabindex="-1" data-danger data-test="board-remove-open" @click="remove"><UIcon name="i-lucide-trash-2" class="icon-m" />{{ t('board.more.remove') }}</button>
    </div>
  </span>
</template>
