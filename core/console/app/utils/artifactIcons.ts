export const FLOW_FORM_ICONS: Record<string, string> = {
  file: "i-lucide-file", link: "i-lucide-link", prototype: "i-lucide-panel-top", captures: "i-lucide-images", questionnaire: "i-lucide-list", dag: "i-lucide-git-branch", server: "i-lucide-server",
};

export const formIconClass = (form: string) => FLOW_FORM_ICONS[form] ?? FLOW_FORM_ICONS.file!;
