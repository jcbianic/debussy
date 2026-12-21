import type { Transition } from "../utils/instance";

export const useInstanceTransition = () => useState<Transition | null>("instance-transition", () => null);
