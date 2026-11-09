// The restart or update followed from the Instance page, shared with whoever asks for it from elsewhere (the header's pill asks an update
// and navigates to the page, which then follows it): see `nextInstanceTransition`.
import type { Transition } from "../utils/instance";

export const useInstanceTransition = () => useState<Transition | null>("instance-transition", () => null);
