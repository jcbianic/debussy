// Ce qu'une page déclare à la coque par `definePageMeta` : ses miettes (voir app/utils/nav.ts, résolues par le layout).
import type { CrumbSpec } from "~/utils/nav";

declare module "#app" {
  interface PageMeta {
    crumbs?: CrumbSpec[];
  }
}

export {};
