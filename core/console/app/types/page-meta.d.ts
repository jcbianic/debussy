// What a page declares to the shell through `definePageMeta`: its crumbs (resolved by the layout), for an Observabilité tab its label and place
// (app/utils/observability.ts), its commands, which it gives their acts while it is shown (useCommands; app/utils/keys.ts), and what it reads
// first (`reads`), asked before the page is there: each a key its composables read as soon as it is set up, or it is asked for nobody (useRead).
import type { RouteLocationNormalized } from "vue-router";
import type { ConsoleRead } from "~/composables/useRead";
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
    reads?: (to: Pick<RouteLocationNormalized, "params" | "query">) => ConsoleRead[];
  }
}

export {};
