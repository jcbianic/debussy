// The kinds of the Library that the layers bring, read from the router (app/utils/libraryKinds.ts), their labels and the messages that count
// them translated in the reader's language: the shell's, naming no brick.
import { libraryKindLinks, type LibraryKindLink } from "~/utils/libraryKinds";

export function useLibraryKinds(): ComputedRef<LibraryKindLink[]> {
  const routes = useRouter().getRoutes();
  const tongue = useTongue();
  return computed(() => libraryKindLinks(routes, tongue.value));   // follows the reader's language
}
