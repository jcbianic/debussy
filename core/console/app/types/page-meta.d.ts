// What a page declares to the shell through `definePageMeta`: its crumbs (resolved by the layout), for an Observabilité tab its label and place
// (app/utils/observability.ts), and its commands, which it gives their acts while it is shown (useCommands; app/utils/keys.ts).
import type { PageCommands } from "~/utils/keys";
import type { CrumbSpec } from "~/utils/nav";
import type { LibraryKindMeta } from "~/utils/libraryKinds";
import type { ObservabilityTab } from "~/utils/observability";

declare module "#app" {
  interface PageMeta {
    crumbs?: CrumbSpec[];
    observability?: ObservabilityTab;
    library?: LibraryKindMeta;
    commands?: PageCommands;
  }
}

export {};
