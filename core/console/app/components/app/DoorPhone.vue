<script setup lang="ts">
const props = defineProps<{ address: string }>();
const { t } = useI18n();
const id = useId();
const open = ref(false);
const code = computed(() => qrPath(props.address));
const shown = useTemplateRef<HTMLElement>("shown");
async function toggle() {
  open.value = !open.value;
  await nextTick();
  shown.value?.scrollIntoView({ block: "nearest" });   // in a short window the door scrolls
}
</script>

<template>
  <div class="door-phone">
    <button type="button" class="door-phone__toggle" :aria-expanded="open" :aria-controls="id" data-test="door-phone" @click="toggle">{{ open ? t('shell.door.phoneHide') : t('shell.door.phone') }}</button>
    <div v-if="open" :id="id" ref="shown" class="door-phone__code" data-test="door-phone-code">
      <svg :viewBox="`0 0 ${code.side} ${code.side}`" role="img" :aria-label="t('shell.door.phoneCode', { address })"><path :d="code.d" /></svg>
      <p>{{ t('shell.door.phoneHow') }}<code>{{ address }}</code></p>
    </div>
  </div>
</template>
