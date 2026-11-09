// What a page declares to the shell through `definePageMeta`: its crumbs (see app/utils/nav.ts, resolved by the
// layout).
import type { CrumbSpec } from "~/utils/nav";

declare module "#app" {
  interface PageMeta {
    crumbs?: CrumbSpec[];
  }
}

export {};
