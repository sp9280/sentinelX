import { create } from "zustand";

const STORAGE_KEY = "sentinelx-theme-mode";

function resolveEffectiveTheme(mode) {
  if (mode === "light" || mode === "dark") return mode;
  if (typeof window !== "undefined" && window.matchMedia) {
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }
  return "dark";
}

function applyThemeToDom(mode) {
  if (typeof document !== "undefined") {
    document.documentElement.setAttribute("data-theme", resolveEffectiveTheme(mode));
  }
}

const initialMode =
  (typeof localStorage !== "undefined" && localStorage.getItem(STORAGE_KEY)) || "system";
applyThemeToDom(initialMode);

export const useThemeStore = create((set) => ({
  mode: initialMode,
  setMode: (mode) => {
    if (typeof localStorage !== "undefined") {
      localStorage.setItem(STORAGE_KEY, mode);
    }
    applyThemeToDom(mode);
    set({ mode });
  },
  syncSystem: () => {
    set((state) => {
      applyThemeToDom(state.mode);
      return state;
    });
  },
}));
