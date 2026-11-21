// How the bricks above show the owners of a mission (`Owners`): the layout reads them from the bricks and provides them; the pages that draw
// missions hand them to the table. Without a layout (a test), none: every owner is shown by its name.
import type { InjectionKey } from "vue";
import type { Owners } from "../utils/owner";

const OWNERS: InjectionKey<Owners> = Symbol("owners");

/** The layout's: how each kind of owner is shown, to the pages below it. */
export function provideOwners(owners: Owners): void {
  provide(OWNERS, owners);
}

/** The owners to give a table of missions. */
export function useOwners(): Owners {
  return inject(OWNERS, {});
}
