// Le comportement DOM de la page d'une carte : défilement vers le panneau, hauteur de la barre d'action, en-tête compact. Rien de métier :
// seulement des éléments et des observateurs (la page lui passe ses refs).
const STICKY = 52 + 44; // en-tête de l'app + en-tête compact
const MIN_VISIBLE = 420;

export function useCardPageChrome(refs: { page: Ref<HTMLElement | null>; head: Ref<HTMLElement | null>; panel: Ref<HTMLElement | null> }, hasVue: () => boolean) {
  const compact = ref(false);
  // Défilement conditionnel : seulement si le panneau n'est pas déjà bien visible (haut sous les éléments collants,
  // et au moins MIN_VISIBLE px entre son haut et la barre d'action).
  function scrollToPanel(instant = false) {
    nextTick(() => {
      const el = refs.panel.value;
      if (!el) return;
      const barH = (refs.page.value?.querySelector<HTMLElement>("section.bar")?.offsetHeight) ?? 76;
      const top = el.getBoundingClientRect().top;
      if (top >= STICKY && window.innerHeight - barH - top >= MIN_VISIBLE) return;
      const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      window.scrollTo({ top: window.scrollY + top - STICKY - 16, behavior: instant || reduce ? "auto" : "smooth" });
    });
  }

  // Hauteur de la barre d'action : réserve de défilement en bas, pour ce qui prend le focus au-dessus d'elle.
  // Le focus dans la barre (sa note, ses boutons) n'a pas de réserve : la barre est collante, donc toujours visible. Avec la réserve,
  // le curseur de la note tombait dans la zone réservée et le navigateur défilait la page jusqu'en bas pour le « montrer », au focus
  // puis à chaque touche (proposition 2026-11-04-d7). La barre grandit ainsi vers le haut, par-dessus le contenu, sans défilement.
  let ro: ResizeObserver | undefined;
  let io: IntersectionObserver | undefined;
  onMounted(() => {
    const bar = refs.page.value?.querySelector<HTMLElement>("section.bar");
    let inBar = false;
    const apply = () => { const h = (bar?.offsetHeight ?? 76) + 16; refs.page.value?.style.setProperty("--bar-h", `${h}px`); document.documentElement.style.scrollPaddingBottom = inBar ? "" : `${h}px`; };
    apply();
    // focusout : relatedTarget est ce qui reçoit le focus ; d'un contrôle de la barre à un autre, la réserve reste levée.
    bar?.addEventListener("focusin", () => { inBar = true; apply(); });
    bar?.addEventListener("focusout", (e) => { inBar = e.relatedTarget instanceof Node && bar.contains(e.relatedTarget); apply(); });
    if (bar && "ResizeObserver" in window) { ro = new ResizeObserver(apply); ro.observe(bar); }
    if (refs.head.value && "IntersectionObserver" in window) {
      io = new IntersectionObserver(([e]) => { compact.value = !!e && !e.isIntersecting && e.boundingClientRect.bottom < STICKY; }, { rootMargin: `-${52}px 0px 0px 0px` });
      io.observe(refs.head.value);
    }
    if (hasVue()) scrollToPanel(true);
  });
  onBeforeUnmount(() => { ro?.disconnect(); io?.disconnect(); document.documentElement.style.scrollPaddingBottom = ""; });

  return { compact, scrollToPanel };
}
