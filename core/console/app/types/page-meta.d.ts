// What a page declares to the shell through `definePageMeta`: its crumbs (see app/utils/nav.ts, resolved by the
// layout), and, for a tab of the Observabilité page, its label and its place (app/utils/observability.ts).
import type { CrumbSpec } from "~/utils/nav";
import type { ObservabilityTab } from "~/utils/observability";

declare module "#app" {
  interface PageMeta {
    crumbs?: CrumbSpec[];
    observability?: ObservabilityTab;
  }
}

export {};
