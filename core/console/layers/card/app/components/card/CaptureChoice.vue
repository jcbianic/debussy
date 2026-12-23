<script setup lang="ts">
// The configurations looked at (card 649): the button says the choice and counts what it sets aside, its popover checks the values axis by axis. Presenter: asks for a choice (`choose`); the rules are `cardConfigSplit`'s.
import type { CardConfigAxis, CardConfigChoice } from "../../utils/cardCaptures";
const { t } = useI18n();
const props = defineProps<{ axes: readonly CardConfigAxis[]; kept: number; aside: number; noted: number; reference: boolean }>();
const emit = defineEmits<{ choose: [choice: CardConfigChoice] }>();
const open = ref(false);
const button = ref<{ $el?: HTMLElement } | HTMLElement | null>(null);
const chosen = computed(() => props.axes.map((a) => a.values.filter((v) => v.on).map((v) => v.value)));
const asideSaid = computed(() => [t("card.captures.aside", { n: props.aside }, props.aside), ...(props.noted ? [t("card.captures.asideNoted", { n: props.noted })] : [])].join(", "));
const label = computed(() => t("card.captures.choiceLabel", { values: chosen.value.map((v) => v.join(", ")).join(", "), aside: asideSaid.value }));
const only = (a: CardConfigAxis, on: boolean) => on && a.values.filter((v) => v.on).length === 1;
function close(e: KeyboardEvent) {
  if (!open.value) return;
  e.preventDefault();
  e.stopPropagation();
  open.value = false;
  nextTick(() => ((button.value as { $el?: HTMLElement } | null)?.$el ?? (button.value as HTMLElement | null))?.focus?.());
}
</script>

<template>
  <span v-if="axes.length" class="card-choice" @keydown.esc="close">
    <UPopover v-model:open="open" :content="{ side: 'bottom', align: 'start', sideOffset: 6 }">
      <UButton ref="button" size="sm" color="neutral" variant="outline" icon="i-lucide-list-filter" trailing-icon="i-lucide-chevron-down" :aria-label="label" :aria-expanded="open" aria-haspopup="dialog" data-test="capture-choice">
        <span class="card-choice__values">
          <template v-for="(values, i) in chosen" :key="i">
            <span v-if="i" class="card-choice__dot" aria-hidden="true" />
            <template v-for="(c, j) in cardConfigIcons(values.map((v) => `=${v}`).join())" :key="j"><UIcon v-if="'icon' in c" :name="c.icon" class="icon-s" /><span v-else class="card-config__text">{{ c.text }}</span></template>
          </template>
        </span>
        <span v-if="aside" class="card-choice__aside num">{{ asideSaid }}</span>
      </UButton>
      <template #content>
        <div class="card-choice__pop" role="dialog" :aria-label="t('card.captures.choice')" @keydown.esc="close">
          <div v-for="a in axes" :key="a.axis" class="card-choice__axis">
            <span class="card-choice__name">{{ a.axis }}</span>
            <span class="card-choice__chips" role="group" :aria-label="a.axis">
              <button
                v-for="v in a.values" :key="v.value" type="button" class="card-choice__chip" :aria-pressed="v.on" :aria-disabled="only(a, v.on) || undefined" :title="only(a, v.on) ? t('card.captures.choiceLast') : undefined"
                :data-test="`capture-choice-${a.axis}-${v.value}`" @click="only(a, v.on) || emit('choose', cardConfigToggled(axes, a.axis, v.value))"
              ><template v-for="(c, j) in cardConfigIcons(`=${v.value}`)" :key="j"><UIcon v-if="'icon' in c" :name="c.icon" class="icon-s" /></template>{{ v.value }} <small class="num">{{ v.count }}</small></button>
            </span>
          </div>
          <div class="card-choice__foot">
            <span class="num">{{ t("card.captures.choiceKept", { kept, n: kept + aside }) }}</span>
            <UButton size="xs" color="neutral" variant="outline" :label="t('card.captures.choiceReference')" :aria-disabled="reference || undefined" data-test="capture-choice-reference" @click="reference || emit('choose', {})" />
            <UButton size="xs" color="neutral" variant="outline" :label="t('card.captures.choiceAll')" :aria-disabled="!aside || undefined" data-test="capture-choice-all" @click="aside && emit('choose', cardConfigAll(axes))" />
          </div>
        </div>
      </template>
    </UPopover>
  </span>
</template>
