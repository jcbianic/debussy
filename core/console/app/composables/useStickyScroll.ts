// Une zone qui défile et reste collée à son bas : les plus récents en bas dès l'ouverture, et tant qu'on y est quand du contenu arrive
// (on ne tire pas quelqu'un qui a remonté lire). `atBottom` dit si on y est ; `follow` est à appeler quand le contenu change.
export function useStickyScroll(scroller: Ref<HTMLElement | undefined>) {
  const atBottom = ref(true);
  const measure = () => {
    const el = scroller.value;
    if (el) atBottom.value = el.scrollHeight - el.scrollTop - el.clientHeight < 40;
  };
  const toBottom = (smooth = false) => nextTick(() => scroller.value?.scrollTo({ top: scroller.value.scrollHeight, behavior: smooth ? "smooth" : "auto" }));
  const follow = () => { if (atBottom.value) void toBottom(); };
  // Une seconde fois un instant plus tard : la mise en page (polices, images) peut allonger la zone après le premier passage.
  onMounted(() => { void toBottom(); setTimeout(() => { void toBottom(); measure(); }, 150); });
  return { atBottom, measure, toBottom, follow };
}
