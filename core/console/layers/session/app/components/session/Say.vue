<script setup lang="ts">
import type { StepRead } from "../../composables/useSessionVerbatim";

const FOLD_LINES = 7;
const props = defineProps<{ text: string; size: number; cut: boolean; read?: Pick<StepRead, "state" | "step"> }>();
const emit = defineEmits<{ unfold: []; retry: [] }>();
const tongue = useTongue();
const { t } = useI18n();
const open = ref(false);
const long = computed(() => props.cut || props.text.split("\n").length > FOLD_LINES);
const whole = computed(() => (props.read?.state === "whole" ? props.read.step?.say || null : null));
function toggle() {
  open.value = !open.value;
  if (open.value && props.cut) emit("unfold");
}
</script>

<template>
  <div v-if="!long" class="say">
    <BaseMarkdown :text="whole ?? text" />
    <div v-if="cut && !whole" class="cut" role="note">{{ shownOf(text, size, tongue) }}</div>
  </div>
  <div v-else class="say" :data-folded="!open || undefined">
    <div class="say__text">
      <BaseMarkdown :text="whole ?? text" />
      <template v-if="open && cut && !whole">
        <div class="cut" role="note">{{ shownOf(text, size, tongue) }}</div>
        <SessionReadNote :state="read?.state" @retry="emit('retry')" />
      </template>
    </div>
    <button type="button" class="say__more" :aria-expanded="open" data-test="say-more" @click="toggle">
      <UIcon :name="open ? 'i-lucide-chevron-up' : 'i-lucide-chevron-down'" class="icon-s" />
      {{ open ? t('session.verbatim.fold') : t('session.verbatim.readAll') }}<span v-if="!open">{{ textSize(size, tongue) }}</span>
    </button>
  </div>
</template>
