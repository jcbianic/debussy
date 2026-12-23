// `<NuxtLink>`, in place of Nuxt's: its rule is utils/link.ts.
import NuxtsLink from "#app/components/nuxt-link";
import { plainLink } from "../utils/link.ts";

export default plainLink(NuxtsLink, useRouter);
