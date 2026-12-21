import type { InjectionKey } from "vue";
import type { Owners } from "../utils/owner";

const OWNERS: InjectionKey<Owners> = Symbol("owners");

export function provideOwners(owners: Owners): void {
  provide(OWNERS, owners);
}

export function useOwners(): Owners {
  return inject(OWNERS, {});
}
