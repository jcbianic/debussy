// The page Planification's commands (ADR 0031): the keys of the sorting. None meets the global map (`g …`, `u`) nor the console's gestures.
import type { PageCommands } from "../../../../app/utils/keys.ts";
import { tk } from "../../../../app/utils/i18n.ts";

export const PLAN_COMMANDS: PageCommands = { page: tk("plan.title"), list: [
  { id: "plan.rank", label: tk("plan.commands.rank"), icon: "i-lucide-check", keys: ["r"] },
  { id: "plan.clarify", label: tk("plan.commands.clarify"), icon: "i-lucide-help-circle", keys: ["p"] },
  { id: "plan.merge", label: tk("plan.commands.merge"), icon: "i-lucide-git-merge", keys: ["m"] },
  { id: "plan.drop", label: tk("plan.commands.drop"), icon: "i-lucide-x", keys: ["x"] },
  { id: "plan.undo", label: tk("plan.commands.undo"), icon: "i-lucide-undo-2", keys: ["z"] },
  { id: "plan.next", label: tk("plan.commands.next"), icon: "i-lucide-chevron-down", keys: ["j"] },
  { id: "plan.previous", label: tk("plan.commands.previous"), icon: "i-lucide-chevron-up", keys: ["k"] },
  { id: "plan.capture", label: tk("plan.commands.capture"), icon: "i-lucide-plus", keys: ["n"] },
] };
