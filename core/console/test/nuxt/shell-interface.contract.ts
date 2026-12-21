/* eslint-disable @typescript-eslint/no-explicit-any, @typescript-eslint/no-empty-object-type -- the contract states the types as they are, `any` and `{}` included */
// The types of the shell's part offered to the extensions' console layers (ADR 0104 D1, card 446): each name of `app/interface.json`, its
// parameters and its result (a function), its props, events and slots (a component). `Equal` is strict: a type that widens, narrows or
// moves fails `pnpm typecheck`, as a name that goes fails lint/interface.test.mjs. Changing one is an amendment of the ADR and a release
// note for the published extensions: edit it here only with them. Nothing runs: the file is read by the type checker alone.
import type { AllowedComponentProps, ComponentCustomProps, MaybeRefOrGetter, Ref, VNodeProps, WatchSource } from "vue";
import type { NuxtError } from "#app";
import type AppPage from "../../app/components/app/Page.vue";
import type BaseComposer from "../../app/components/base/Composer.vue";
import type BaseFold from "../../app/components/base/Fold.vue";
import type { onConsoleEvent, ConsoleEvent} from "../../app/composables/useConsoleEvents";
import type { provideExtensionActs, useCommands } from "../../app/composables/useKeymap";
import type { provideOverlay } from "../../app/composables/useOverlays";
import type { useActiveField } from "../../app/composables/useActiveField";
import type { useAct } from "../../app/composables/useAct";
import type { useFormat } from "../../app/composables/useFormat";
import type { useGateway } from "../../app/composables/useGateway";
import type { useNow } from "../../app/composables/useNow";
import type { usePolledRead } from "../../app/composables/usePolledRead";
import type { tk } from "../../app/utils/i18n";
import type { writeField, TextField} from "../../app/utils/fields";
import type { ComposerSurface } from "../../app/utils/reword";
import type { ExtensionCommandSpec } from "../../app/utils/keys";
import type { ExtensionNavSpec } from "../../app/utils/nav";
import type { Tone } from "../../app/utils/tone";
import type { RailFlag } from "../../app/utils/rail";

// What `refresh` takes (Nuxt's own, stated here: `#app` does not export it).
interface AsyncDataExecuteOptions { dedupe?: "cancel" | "defer"; cause?: "initial" | "refresh:hook" | "refresh:manual" | "watch"; cachedData?: any; signal?: AbortSignal; timeout?: number }
type Equal<A, B> = (<T>() => T extends A ? 1 : 2) extends (<T>() => T extends B ? 1 : 2) ? true : false;
type Expect<T extends true> = T;
type Flat<T> = { -readonly [K in keyof T]: T[K] };
type Props<C> = C extends abstract new (...args: never[]) => { $props: infer P } ? Flat<Omit<P, keyof VNodeProps | keyof AllowedComponentProps | keyof ComponentCustomProps>> : never;
type Slots<C> = C extends abstract new (...args: never[]) => { $slots: infer S } ? Flat<{ [K in keyof S as string extends K ? never : K]: S[K] }> : never;
type Emit<C> = C extends abstract new (...args: never[]) => { $emit: infer E } ? E : never;
type Acts = Readonly<Record<string, (() => void) | undefined>>;
type Slot = ((props: {}) => any) | undefined;  

// ---- the frame, the fold, the composer: components
type _AppPageProps = Expect<Equal<Props<typeof AppPage>, { railLabel?: string; head?: "line" | "card"; needs?: number; focus?: boolean; wide?: boolean; railWide?: boolean; move?: "forward" | "back"; keepTools?: boolean; onArrived?: (() => any) | undefined }>>;
type _AppPageSlots = Expect<Equal<Slots<typeof AppPage>, { title?: Slot; meta?: Slot; description?: Slot; actions?: Slot; tools?: Slot; default?: Slot; rail?: Slot }>>;
type _AppPageEmit = Expect<Equal<Emit<typeof AppPage>, (event: "arrived") => void>>;

type _BaseFoldProps = Expect<Equal<Props<typeof BaseFold>, { name: string; title: string; icon: string; count?: string | number; countTitle?: string; tone?: Tone; countLabel?: string; open?: boolean; "onUpdate:open"?: ((value: boolean) => any) | undefined; flag?: RailFlag }>>;
type _BaseFoldSlots = Expect<Equal<Slots<typeof BaseFold>, { meta?: Slot; actions?: Slot; default?: Slot }>>;

type _BaseComposerProps = Expect<Equal<Props<typeof BaseComposer>, { placeholder?: string; busy?: boolean; failure?: string; label?: string; icon?: string; optional?: boolean; mode?: "conversation" | "form"; surface: ComposerSurface; about?: string; modelValue: string; files?: File[] | undefined; onSubmit?: (() => any) | undefined; "onUpdate:modelValue"?: ((value: string) => any) | undefined; "onUpdate:files"?: ((value: File[] | undefined) => any) | undefined }>>;

// ---- reading, acting, formatting, time
type _usePolledRead = Expect<Equal<typeof usePolledRead, <T, D = undefined>(
  key: MaybeRefOrGetter<string>,
  fetch: () => Promise<T>,
  o?: { watch?: WatchSource[]; ms?: number; when?: (data: T | D | undefined) => boolean; during?: () => boolean; outside?: boolean; fresh?: boolean; default?: () => D },
) => { data: Ref<T | D>; error: Ref<NuxtError<unknown> | undefined>; refresh: (opts?: AsyncDataExecuteOptions) => Promise<void>; ready: Promise<undefined> }>>;
type _useGateway = Expect<Equal<ReturnType<typeof useGateway>, typeof $fetch>>;
type _useAct = Expect<Equal<ReturnType<typeof useAct>, { busy: Ref<boolean>; failure: Ref<string>; run: (fn: () => Promise<unknown>) => Promise<boolean> }>>;
type _useFormat = Expect<Equal<ReturnType<typeof useFormat>, {
  zone: Ref<string>;
  hour: (iso: string | null | undefined) => string;
  shortTime: (iso: string | null | undefined) => string;
  dayTime: (at: string | number) => string;
  duration: (start: string, end: string | null, now: number) => string;
  lasting: (seconds: number) => string;
  ago: (iso: string | null | undefined, now: number) => string;
}>>;
type _useNow = Expect<Equal<ReturnType<typeof useNow>, Ref<number>>>;
type _tk = Expect<Equal<typeof tk, <K extends MessageKey>(key: K) => K>>;

// ---- the keyboard and the hooks of ADR 0057 D11
type _useCommands = Expect<Equal<typeof useCommands, (acts: () => Acts) => void>>;
type _provideExtensionActs = Expect<Equal<Parameters<typeof provideExtensionActs>, [acts: () => Acts]>>;
type _provideOverlay = Expect<Equal<Parameters<typeof provideOverlay>[0], import("vue").Component>>;
type _useActiveField = Expect<Equal<ReturnType<typeof useActiveField>, Readonly<Ref<TextField | null>>>>;
type _writeField = Expect<Equal<Parameters<typeof writeField>, [field: TextField, text: string]>>;
type _writeFieldReturn = Expect<Equal<ReturnType<typeof writeField>, void>>;
type _onConsoleEvent = Expect<Equal<Parameters<typeof onConsoleEvent>, [listener: (event: ConsoleEvent) => void]>>;
type _onConsoleEventReturn = Expect<Equal<ReturnType<typeof onConsoleEvent>, () => void>>;

// ---- the keys of app.config a layer fills
type _extensionCommands = Expect<Equal<ReturnType<typeof useAppConfig>["extensionCommands"], ExtensionCommandSpec[]>>;
type _extensionNav = Expect<Equal<ReturnType<typeof useAppConfig>["extensionNav"], ExtensionNavSpec[]>>;

export {};
