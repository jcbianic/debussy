// The Organisation page's view: the one its URL asks for, else the one this browser kept from its last visit (a cookie, like the folded
// rail), and the act that shows another, written in both.
import { type OrganisationView, organisationView, organisationViewQuery } from "../utils/organisation";

export function useOrganisationView() {
  const route = useRoute();
  const router = useRouter();
  const kept = usePref<string>("debussy-organisation-view", "");   // none kept: `organisationView` says which
  const view = computed(() => organisationView(route.query, kept.value));
  const show = (v: OrganisationView) => {
    kept.value = v;
    return router.replace({ query: organisationViewQuery(v) });
  };
  return { view, show };
}
