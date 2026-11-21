// The page Skills' entry in the shell's sidebar (ADR 0077): the instance's skills, pulled from its libraries or its own, and its shortcut (g k).
export function useSkillsNav(): ComputedRef<NavItem> {
  return computed(() => ({ id: "skills", to: "/skills", match: "/skills", label: "Skills", icon: "i-lucide-library", keys: ["g k"] }));
}
