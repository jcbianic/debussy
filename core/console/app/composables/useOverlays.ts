import type { Component } from "vue";

const overlays = shallowRef<Component[]>([]);

export function provideOverlay(overlay: Component) {
  if (import.meta.client) overlays.value = [...overlays.value, overlay];
}

export const useOverlays = (): Readonly<Ref<Component[]>> => overlays;
