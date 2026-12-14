// The icon of an artifact's form, as a Nuxt UI class: the shell's, for the layers that draw a type of artifact (the board's workflow, the card's bar of the artifacts). Tested by `pnpm test`.
/** The icons of the forms of an artifact as Nuxt UI classes (HTML, outside a drawing), by form. */
export const FLOW_FORM_ICONS: Record<string, string> = {
  file: "i-lucide-file", link: "i-lucide-link", prototype: "i-lucide-panel-top", captures: "i-lucide-images", questionnaire: "i-lucide-list", dag: "i-lucide-git-branch", server: "i-lucide-server",
};

/** The icon of a form, `file`'s when it is none we know. */
export const formIconClass = (form: string) => FLOW_FORM_ICONS[form] ?? FLOW_FORM_ICONS.file!;
