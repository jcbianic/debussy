const active = shallowRef<TextField | null>(null);
let following: (() => void) | undefined;

export function useActiveField(): Readonly<Ref<TextField | null>> {
  if (import.meta.client && !following) {
    following = trackActiveField(document, (field) => { active.value = field; });
    useRouter().afterEach(() => { active.value = null; });
  }
  return active;
}
