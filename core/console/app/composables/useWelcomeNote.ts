/** Whether the Home still owes this browser its note of welcome: set when a Director enters for the first time (`/welcome`, or the first login), unset when they close it. */
export const useWelcomeNote = () => usePref<boolean>("debussy-welcome", false);
