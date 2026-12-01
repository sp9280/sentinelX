import { useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { queryClient } from "./queryClient";
import { attemptRefresh } from "../core/api/client";
import { useAuthStore } from "../core/auth/useAuthStore";
import { useThemeStore } from "../core/theme/useThemeStore";
import { ErrorBoundary } from "../components/feedback/ErrorBoundary";
import { LoadingSkeleton } from "../components/feedback/States";
import { AppShell } from "../components/layout/AppShell";
import { LoginPage } from "../features/authentication/LoginPage";
import { OverviewPage } from "../features/dashboard/OverviewPage";
import { EventsPage } from "../features/event-monitoring/EventsPage";
import { IncidentsPage } from "../features/incidents/IncidentsPage";
import { RulesPage } from "../features/threat-detection/RulesPage";
import { AssetsPage } from "../features/assets/AssetsPage";
import { IntelligencePage } from "../features/threat-intelligence/IntelligencePage";
import { BehaviorPage } from "../features/user-behavior/BehaviorPage";
import { NotificationsPage } from "../features/notifications/NotificationsPage";
import { AuditPage } from "../features/audit/AuditPage";
import { ReportsPage } from "../features/reports/ReportsPage";
import { SettingsPage } from "../features/settings/SettingsPage";

function ProtectedRoute({ children }) {
  const { isAuthenticated, isBootstrapping } = useAuthStore();
  if (isBootstrapping) {
    return (
      <div style={{ padding: 32 }}>
        <LoadingSkeleton rows={6} />
      </div>
    );
  }
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

export function App() {
  const syncSystem = useThemeStore((s) => s.syncSystem);
  const finishBootstrap = useAuthStore((s) => s.finishBootstrap);

  useEffect(() => {
    attemptRefresh().finally(() => finishBootstrap());
    const mq = window.matchMedia?.("(prefers-color-scheme: dark)");
    if (!mq) return;
    const handler = () => syncSystem();
    mq.addEventListener?.("change", handler);
    return () => mq.removeEventListener?.("change", handler);
  }, []);

  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <AppShell />
                </ProtectedRoute>
              }
            >
              <Route index element={<OverviewPage />} />
              <Route path="events" element={<EventsPage />} />
              <Route path="incidents" element={<IncidentsPage />} />
              <Route path="rules" element={<RulesPage />} />
              <Route path="assets" element={<AssetsPage />} />
              <Route path="intelligence" element={<IntelligencePage />} />
              <Route path="behavior" element={<BehaviorPage />} />
              <Route path="notifications" element={<NotificationsPage />} />
              <Route path="audit" element={<AuditPage />} />
              <Route path="reports" element={<ReportsPage />} />
              <Route path="settings" element={<SettingsPage />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}

export default App;
