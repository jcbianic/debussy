// The text field being typed in, for an extension's console layer that acts on it (ADR 0057, D11): a delegated listener on the document
// (focusin, focusout), installed once when the first layer asks, so no page and no field is touched and a field a layer adds tomorrow is
// covered. Without a layer that asks, nothing listens. The field is none when focus leaves it and when the page changes. A button the
// layer draws near the field keeps its focus by `@pointerdown.prevent`, or the field is lost before the click lands.
const active = shallowRef<TextField | null>(null);
let following: (() => void) | undefined;

export function useActiveField(): Readonly<Ref<TextField | null>> {
  if (import.meta.client && !following) {
    following = trackActiveField(document, (field) => { active.value = field; });
    useRouter().afterEach(() => { active.value = null; });
  }
  return active;
}
