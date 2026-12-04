/* Commands: copy one, or select it where the clipboard is refused. */
(() => {
  const SAY = {
    copied: { en: "Copied", fr: "Copié" },
    selected: { en: "Selected", fr: "Sélectionné" },
    selected_command: { en: "Selected", fr: "Sélectionnée" },
    command_copied_sr: { en: "Command copied.", fr: "Commande copiée." },
    command_selected_sr: { en: "Command selected: copy it with your keyboard.", fr: "Commande sélectionnée~: copiez-la au clavier." },
    prompt_copied_sr: { en: "Prompt copied.", fr: "Prompt copié." },
    prompt_selected_sr: { en: "Prompt selected: copy it with your keyboard.", fr: "Prompt sélectionné~: copiez-le au clavier." },
  };
  const copyStatus = document.querySelector("#copy-status");
  document.querySelectorAll("[data-copy]").forEach((btn) => {
    const label = btn.querySelector("[data-t]"), block = document.getElementById(btn.dataset.copy), what = btn.dataset.what;
    const text = () => [...block.querySelectorAll("code")].map((c) => c.textContent).join("\n");
    let timer = 0;
    const flag = (k) => {
      label.textContent = Lang.say(SAY[`${k}_${what}`] ?? SAY[k]); copyStatus.textContent = Lang.say(SAY[`${what}_${k}_sr`]); btn.toggleAttribute("data-done", k === "copied");
      clearTimeout(timer);
      timer = setTimeout(() => { label.innerHTML = Lang.t("copy"); btn.removeAttribute("data-done"); copyStatus.textContent = ""; }, 2200);
    };
    btn.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(text()); flag("copied"); }
      catch { getSelection().selectAllChildren(block); flag("selected"); }
    });
  });
})();
