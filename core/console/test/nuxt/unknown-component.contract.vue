<!-- Read by the type checker alone, as shell-interface.contract.ts: a component nobody has is an error. `pnpm typecheck` takes out of Nuxt's types the components that no template says
(scripts/typecheck.mjs): one taken out by mistake is said where it is drawn, never left to take any prop. -->
<template>
  <!-- @vue-expect-error no such component -->
  <NoSuchComponent />
</template>
