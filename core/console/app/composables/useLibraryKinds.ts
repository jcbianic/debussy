// The kinds of the Library that the layers bring, read from the router (app/utils/libraryKinds.ts): the shell's, naming no brick.
import { libraryKindLinks } from "~/utils/libraryKinds";

export function useLibraryKinds(): ComputedRef<ReturnType<typeof libraryKindLinks>> {
  const routes = useRouter().getRoutes();
  const tongue = useTongue();
  return computed(() => libraryKindLinks(routes, tongue.value));   // follows the reader's language
}
