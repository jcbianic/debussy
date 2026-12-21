<script setup lang="ts">
import type { Kept } from "../../composables/useCurtain";

const open = defineModel<boolean>("open", { required: true });
const props = defineProps<{ hub: Hub; kept?: Kept | null; here?: string | null }>();
const { t } = useI18n();
const room = ref(false);
let query: MediaQueryList | undefined;
const read = () => { room.value = query?.matches ?? false; };
const hung = computed(() => room.value && !sceneOr(props.kept?.scene));
const note = (item: NavItem) => (item.paused ? t("shell.curtain.hub.paused") : (item.badgeLabel ?? (item.badge ? String(item.badge) : null)));
const root = useTemplateRef<HTMLElement>("root");
const links = () => [...(root.value?.querySelectorAll<HTMLElement>(".hub__link") ?? [])];   // the signs', then the legend's (not the scene's own listening line)
let before: HTMLElement | null = null;   // what had the focus: it gets it back
const close = () => { open.value = false; };
watch(open, async (shown) => {
  if (!shown) { before?.focus({ preventScroll: true }); before = null; return; }
  before = document.activeElement instanceof HTMLElement ? document.activeElement : null;
  await nextTick();
  links()[0]?.focus({ preventScroll: true });
}, { immediate: true });
const keydown = (e: KeyboardEvent) => { if (open.value && e.key === "Escape") close(); };
onMounted(() => { window.addEventListener("keydown", keydown); query = window.matchMedia(SIGNS); read(); query.addEventListener("change", read); });
onBeforeUnmount(() => { window.removeEventListener("keydown", keydown); query?.removeEventListener("change", read); });
const STEP: Record<string, number> = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 };
const walk = (e: KeyboardEvent) => {
  const step = STEP[e.key];
  if (!step) return;
  e.preventDefault();
  const all = links(), at = all.indexOf(document.activeElement as HTMLElement);
  all[(at + step + all.length) % all.length]?.focus({ preventScroll: true });
};
const away = (e: MouseEvent) => { if (!(e.target as Element).closest(".hub__tag, .hub__legend")) close(); };
</script>

<template>
  <div v-if="open" ref="root" class="hub" :data-hung="hung || undefined" role="dialog" aria-modal="true" :aria-label="t('shell.curtain.hub.title')" data-test="curtain-hub" @click="away" @keydown="walk">
    <AppCurtain state="hub" :kept="kept">
      <nav class="hub__signs" :aria-label="t('shell.curtain.hub.signs')">
        <div v-for="sign in hub.signs" :key="sign.landmark" class="hub__sign" :data-side="sign.mark.side" :data-end="sign.mark.end || undefined" :style="{ '--sk-hub-x': sign.mark.x, '--sk-hub-y': sign.mark.y, '--sk-hub-reach': sign.mark.reach }" :data-test="`hub-${sign.landmark}`">
          <div class="hub__tag">
            <NuxtLink v-for="item in sign.items" :key="item.id" :to="item.to" class="hub__link" :data-paused="item.paused || undefined" :data-test="`hub-link-${item.id}`">
              <UIcon :name="item.icon" class="hub__icon" />
              <span class="hub__label">{{ item.label }}</span>
              <small v-if="note(item)" class="hub__note" :data-tone="item.badgeTone">{{ note(item) }}</small>
              <span v-if="item.keys?.length" class="hub__keys"><UKbd v-for="(k, i) in kbds(item.keys[0])" :key="i" :value="k" /></span>
            </NuxtLink>
          </div>
        </div>
      </nav>
      <div class="hub__legend">
        <button type="button" class="hub__link hub__resume" data-test="hub-resume" @click="close">
          <UIcon name="i-lucide-undo-2" class="hub__icon" /><span class="hub__label">{{ t("shell.curtain.hub.resume") }}</span>
          <small v-if="here" class="hub__note">{{ here }}</small><span class="hub__keys"><UKbd :value="t('shell.curtain.hub.escape')" /></span>
        </button>
        <NuxtLink v-for="item in hub.shore" :key="item.id" :to="item.to" class="hub__link" :data-test="`hub-link-${item.id}`">
          <UIcon :name="item.icon" class="hub__icon" /><span class="hub__label">{{ item.label }}</span>
        </NuxtLink>
      </div>
    </AppCurtain>
  </div>
</template>
