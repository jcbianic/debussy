<script setup lang="ts">
// The cartouche at the end of the run bar: what the session was really given. Folded, a chip (who speaks, the lines of the instructions and
// of the brief, an alert when there is one); unfolded, a panel of three tabs, Persona, Instructions and Brief, each with its text and a
// « Copier ». It shows the text in force, the one the session was born with, never the last text given. A free session says nothing is
// injected and never opens. The conversation holds `open` and `tab`. Presenter.
import type { Voice } from "~/utils/persona";
import { IN_FORCE_TABS, sessionInForceFrozen, sessionInForceLines, sessionInForceState, sessionInForceWhen, type InForceTab } from "../../utils/sessionInForce.ts";
import type { InForceView } from "../../utils/sessions";

const props = defineProps<{ inForce: InForceView; voice: Voice; started?: string; unapplied?: boolean }>();
const open = defineModel<boolean>("open", { default: false });
const tab = defineModel<InForceTab>("tab", { default: "instructions" });
const { t } = useI18n();
const { shortTime } = useFormat();
const root = ref<HTMLElement>();
const panel = ref<HTMLElement>();
const broken = ref(false);
const copied = ref(false);
let timer: ReturnType<typeof setTimeout> | undefined;

const state = computed(() => sessionInForceState(props.inForce));
const free = computed(() => state.value === "free");
const shown = computed(() => open.value && !free.value);
const lines = computed(() => ({ instructions: sessionInForceLines(props.inForce.text), brief: sessionInForceLines(props.inForce.brief) }));
const alerted = computed(() => state.value === "bare" || !!props.unapplied);
const who = computed(() => (state.value === "bare" ? t("session.inForce.chip.bare") : props.voice.name));
const title = computed(() => free.value ? t("session.inForce.freeTitle") : state.value === "unkept" ? t("session.inForce.empty.unkept") : t("session.inForce.chip.title", { who: props.voice.name, instructions: lines.value.instructions, brief: lines.value.brief }));
const since = computed(() => { const w = sessionInForceWhen(props.inForce); return w.start ? t("session.inForce.since.start") : t("session.inForce.since.run", { n: w.n }); });
const when = (part: InForceTab) => part === "brief" ? t("session.inForce.when.once") : sessionInForceWhen(props.inForce).start ? t("session.inForce.when.start") : t("session.inForce.when.run", { n: props.inForce.run });
const ICONS: Record<InForceTab, string> = { persona: "i-lucide-user", instructions: "i-lucide-file-text", brief: "i-lucide-mail" };
const labels = computed<Record<InForceTab, string>>(() => ({ persona: t("session.inForce.tab.persona"), instructions: t("session.inForce.tab.instructions"), brief: t("session.inForce.tab.brief") }));
const options = computed(() => IN_FORCE_TABS.map((id) => ({ id, label: labels.value[id], icon: ICONS[id], hint: when(id), tag: id === "persona" ? undefined : String(lines.value[id]) })));

/** What the tab shows: its text, or the sentence of its absence (the kept text altered nothing: what is shown is what was kept). */
const body = computed(() => {
  const v = props.inForce;
  const unkept = state.value === "unkept";
  if (tab.value === "brief") return { text: v.brief, empty: v.brief ? "" : t("session.inForce.empty.brief") };
  if (unkept) return { text: "", empty: t("session.inForce.empty.unkept") };
  if (tab.value === "persona") return { text: v.persona, empty: v.persona ? "" : t("session.inForce.empty.persona") };
  const none = state.value === "bare" ? t("session.inForce.empty.instructions") : t("session.inForce.empty.noInstructions");
  return { text: v.text, empty: v.text ? "" : none };
});
const bar = computed(() => {
  if (body.value.empty) return "";
  if (tab.value === "brief") return t("session.inForce.bar.brief");
  if (tab.value === "persona") return `${since.value} ${t("session.inForce.bar.persona")}`;
  return sessionInForceFrozen(props.inForce) ? `${since.value} ${t("session.inForce.bar.instructions")}` : since.value;
});
const alert = computed(() => props.unapplied ? t("session.inForce.unapplied.title") : state.value === "bare" ? t("session.inForce.empty.bare") : "");

function toggle() { if (!free.value) open.value = !open.value; }
function copy() {
  void navigator.clipboard?.writeText(body.value.text).catch(() => {});
  copied.value = true;
  clearTimeout(timer);
  timer = setTimeout(() => { copied.value = false; }, 1400);
}
// What opens it from outside (the mark of a run) is not an outside click.
function outside(e: MouseEvent) {
  const target = e.target as Element | null;
  if (shown.value && root.value && !root.value.contains(target) && !target?.closest("[data-opens=in-force]")) open.value = false;
}
watch(shown, (s) => { if (s) void nextTick(() => panel.value?.focus()); });
watch(() => props.voice.face, () => { broken.value = false; });
onMounted(() => document.addEventListener("click", outside));
onBeforeUnmount(() => { document.removeEventListener("click", outside); clearTimeout(timer); });
</script>

<template>
  <div ref="root" class="inforce" data-test="inforce" @keydown.esc="open = false">
    <button type="button" class="inforce__chip" data-test="inforce-chip" :title="title" :aria-label="title" aria-haspopup="dialog" :aria-expanded="shown" :aria-disabled="free || undefined" @click="toggle">
      <template v-if="free">
        <span class="inforce__bit" data-tone="muted"><UIcon name="i-lucide-ban" class="icon-s" /><span class="inforce__word">{{ t('session.inForce.chip.free') }}</span></span>
      </template>
      <template v-else>
        <img v-if="voice.face && !broken && state !== 'bare'" class="persona__face persona__face--s" :src="voice.face" alt="" @error="broken = true">
        <span v-else class="persona__face persona__face--s persona__initial inforce__face" :data-bare="state === 'bare' || undefined" aria-hidden="true">{{ who.charAt(0).toUpperCase() }}</span>
        <span class="inforce__who">{{ who }}</span>
        <span v-if="state === 'unkept'" class="inforce__bit" data-tone="muted">{{ t('session.inForce.chip.unkept') }}</span>
        <span v-else class="inforce__bit" :data-tone="lines.instructions ? undefined : 'muted'"><UIcon name="i-lucide-file-text" class="icon-s" /><span class="num">{{ lines.instructions }}</span></span>
        <span class="inforce__bit" :data-tone="lines.brief ? undefined : 'muted'"><UIcon name="i-lucide-mail" class="icon-s" /><span class="num">{{ lines.brief }}</span></span>
        <span v-if="alerted" class="inforce__bit" data-tone="warn"><UIcon name="i-lucide-triangle-alert" class="icon-s" /><span class="sr-only">{{ t('session.inForce.chip.alert') }}</span></span>
        <UIcon name="i-lucide-chevron-down" class="icon-s inforce__chev" />
      </template>
    </button>
    <template v-if="shown">
      <div class="inforce__scrim" @click="open = false" />
      <div ref="panel" class="inforce__panel" data-test="inforce-panel" role="dialog" tabindex="-1" :aria-label="t('session.inForce.label')">
        <div class="inforce__head">
          <h3 data-test="inforce-head">{{ t('session.inForce.head', { date: started ? shortTime(started) : "" }) }}</h3>
          <button type="button" class="inforce__close" :aria-label="t('session.inForce.close')" @click="open = false"><UIcon name="i-lucide-x" class="icon-m" /></button>
        </div>
        <p v-if="alert" class="inforce__alert" data-test="inforce-alert"><UIcon name="i-lucide-triangle-alert" class="icon-m" />{{ alert }}</p>
        <BaseSegmented v-model="tab" class="inforce__tabs" data-test="inforce-tabs" :options="options" :label="t('session.inForce.parts')" />
        <div class="inforce__body">
          <p v-if="bar" class="inforce__bar">
            <span data-test="inforce-bar">{{ bar }}</span>
            <button v-if="body.text" type="button" class="inforce__copy" data-test="inforce-copy" :data-done="copied || undefined" @click="copy"><UIcon :name="copied ? 'i-lucide-check' : 'i-lucide-copy'" class="icon-s" />{{ copied ? t('session.inForce.copied') : t('session.inForce.copy') }}</button>
          </p>
          <p v-if="body.empty" class="inforce__empty" data-test="inforce-empty">{{ body.empty }}</p>
          <div v-else-if="tab === 'persona'" class="inforce__persona">
            <b>{{ voice.name }}</b>
            <p class="inforce__text" data-test="inforce-text">{{ body.text }}</p>
          </div>
          <p v-else class="inforce__text" data-test="inforce-text">{{ body.text }}</p>
        </div>
      </div>
    </template>
  </div>
</template>
