<script setup lang="ts">
// A tooltip made when it may be needed: a tooltip of Nuxt UI is a dozen components even closed, and the sidebar and the rail have one an entry. What it
// wraps, one element, is drawn alone until a pointer enters it or the keyboard reaches it. `off`: it says nothing, and is never made, but is drawn the same:
// an entry's key, read by the browser alone, may come before the page hydrates. `disabled`: it says nothing for now, and what it wraps stays the same element.
import { cloneVNode, Comment, type VNode } from "vue";

const props = defineProps<{ text: string; off?: boolean; disabled?: boolean; kbds?: string[]; delayDuration?: number; content?: { side?: "top" | "right" | "bottom" | "left" } }>();
const slots = defineSlots<{ default: () => VNode[] }>();
const made = ref(false);

/* Made around what it wraps, it draws it anew: never under a finger or a mouse that is down on it (a press would be lost), and the keyboard's focus is given back. */
const point = (e: PointerEvent) => { if (e.pointerType !== "touch" && !e.buttons) made.value = true; };
const reach = async (e: FocusEvent) => {
  const el = e.target as HTMLElement;
  if (!el.matches(":focus-visible")) return;
  const at = el.parentElement;
  const place = at ? [...at.children].indexOf(el) : -1;
  made.value = true;
  await nextTick();
  const anew = at?.children[place];
  (anew?.matches(el.tagName) ? anew as HTMLElement : anew?.querySelector<HTMLElement>(el.tagName))?.focus();
};
const Alone = () => { const [one] = slots.default().filter((v) => v.type !== Comment); return one && (props.off ? one : cloneVNode(one, { onPointerenter: point, onFocus: reach })); };
</script>

<template>
  <UTooltip v-if="made && !off" :text="text" :kbds="kbds" :content="content" :delay-duration="delayDuration" :disabled="disabled"><slot /></UTooltip>
  <Alone v-else />
</template>
