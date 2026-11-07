// Un calcul dérivé qui ne se refait que si l'une de ses entrées change d'identité, et qui rend alors le même résultat qu'avant sinon.
// Vue ne prévient ses dépendants que lorsque le résultat d'un `computed` change : avec le partage structurel d'un snapshot
// (`share`), une entrée inchangée évite le recalcul ET le réaffichage de tout ce qui lit le résultat.
import { computed } from "vue";

type Mutable<A extends readonly unknown[]> = { -readonly [K in keyof A]: A[K] };

export function stable<A extends readonly unknown[], R>(inputs: () => A, make: (...args: Mutable<A>) => R) {
  let last: { args: A; result: R } | undefined;
  return computed<R>(() => {
    const args = inputs();
    if (last && args.every((arg, i) => Object.is(arg, last!.args[i]))) return last.result;
    const result = make(...(args as Mutable<A>));
    last = { args, result };
    return result;
  });
}
