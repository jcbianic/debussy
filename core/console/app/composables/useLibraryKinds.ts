import { libraryKindLinks, type LibraryKindLink } from "../utils/libraryKinds";

export function useLibraryKinds(): ComputedRef<LibraryKindLink[]> {
  const routes = useRouter().getRoutes();
  const tongue = useTongue();
  return computed(() => libraryKindLinks(routes, tongue.value));
}
