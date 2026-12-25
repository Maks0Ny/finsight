import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation } from "react-router";
import { getAccessToken } from "../shared/api/authTokens";
import { AppLayout, OrganizationLayout } from "../pages/app/layout/AppLayout";
import { DatasetLayout } from "../pages/dataset/DatasetLayout";
import { LoginPage } from "../pages/auth/LoginPage";
import { RegisterPage } from "../pages/auth/RegisterPage";
import { AboutPage } from "../pages/about/AboutPage";
import { PrivacyPage } from "../pages/legal/PrivacyPage";
import { DashboardPage } from "../pages/dashboard/DashboardPage";
import { DatasetPage } from "../pages/dataset/DatasetPage";
import { DatasetDetailsPage } from "../pages/dataset/DatasetDetailsPage";
import { TransactionsPage } from "../pages/transactions/TransactionsPage";
import { AnalyticsPage } from "../pages/analytics/AnalyticsPage";
import { ExperimentsPage } from "../pages/experiments/ExperimentsPage";
import { ReportsPage } from "../pages/reports/ReportsPage";
import { TeamPage } from "../pages/team/TeamPage";
import { CreateOrganizationPage } from "../pages/organization/CreateOrganizationPage";
import { ProfilePage, SettingsPage } from "../pages/settings/SettingsPage";

function RequireLogin() {
  const { pathname, search } = useLocation();
  return getAccessToken() ? <AppLayout /> : <Navigate to="/login" replace state={{ from: pathname + search }} />;
}

function GuestPages() {
  return getAccessToken() ? <Navigate to="/dashboard" replace /> : <Outlet />;
}

function Home() {
  return <Navigate to={getAccessToken() ? "/dashboard" : "/login"} replace />;
}

export function AppRouter() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/about" element={<AboutPage />} />
        <Route path="/privacy" element={<PrivacyPage />} />

        <Route element={<GuestPages />}>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
        </Route>

        <Route element={<RequireLogin />}>
          <Route path="/organizations/create" element={<CreateOrganizationPage />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/settings" element={<SettingsPage />} />

          <Route element={<OrganizationLayout />}>
            <Route path="/datasets" element={<DatasetPage />} />
            <Route path="/datasets/:datasetId" element={<DatasetDetailsPage />} />
            <Route path="/team" element={<TeamPage />} />

            <Route element={<DatasetLayout />}>
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/transactions" element={<TransactionsPage />} />
              <Route path="/analytics" element={<AnalyticsPage />} />
              <Route path="/experiments" element={<ExperimentsPage />} />
              <Route path="/reports" element={<ReportsPage />} />
            </Route>
          </Route>
        </Route>

        <Route path="*" element={<Home />} />
      </Routes>
    </BrowserRouter>
  );
}
