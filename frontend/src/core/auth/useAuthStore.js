import { create } from "zustand";

export const useAuthStore = create((set, get) => ({
  accessToken: null,
  user: null,
  organization: null,
  permissions: [],
  roles: [],
  isAuthenticated: false,
  isBootstrapping: true,

  setSession: ({ accessToken, user, organization, permissions, roles = [] }) =>
    set({
      accessToken,
      user,
      organization,
      permissions: permissions || [],
      roles,
      isAuthenticated: Boolean(accessToken),
      isBootstrapping: false,
    }),

  clearSession: () =>
    set({
      accessToken: null,
      user: null,
      organization: null,
      permissions: [],
      roles: [],
      isAuthenticated: false,
      isBootstrapping: false,
    }),

  finishBootstrap: () => set({ isBootstrapping: false }),

  hasPermission: (permKey) => get().permissions.includes(permKey),
}));
