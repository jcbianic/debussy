// What an extension's console layer draws over the page, outside any component of Debussy (ADR 0057, D11): the layer's plugin gives a
// component (`provideOverlay`), the layout draws each one once, in the browser only (what floats near a field has nothing to say to the
// server). Without a layer that gives one, nothing is drawn.
import type { Component } from "vue";

const overlays = shallowRef<Component[]>([]);

/** For an extension's plugin: a component the layout draws over every page of the shell, for as long as the console lives. */
export function provideOverlay(overlay: Component) {
  if (import.meta.client) overlays.value = [...overlays.value, overlay];
}

/** For the layout: the overlays now. */
export const useOverlays = (): Readonly<Ref<Component[]>> => overlays;
