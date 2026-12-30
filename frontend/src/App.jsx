import React, { useEffect, useState } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ThemeProvider } from './context/ThemeContext';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ToastProvider } from './context/ToastContext';
import { apiRequest } from './api';
import Layout from './components/Layout';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import InventoryPage from './pages/InventoryPage';
import ScannerPage from './pages/ScannerPage';
import BillingPage from './pages/BillingPage';
import ForecastingPage from './pages/ForecastingPage';
import ExpiryRiskPage from './pages/ExpiryRiskPage';
import RecommendationsPage from './pages/RecommendationsPage';
import RedistributionPage from './pages/RedistributionPage';
import SuppliersPage from './pages/SuppliersPage';
import AlertsPage from './pages/AlertsPage';
import ReportsPage from './pages/ReportsPage';
import ModelPerformancePage from './pages/ModelPerformancePage';
import SettingsPage from './pages/SettingsPage';

function ProtectedShell() {
  const { user, loading } = useAuth();
  const [selectedBranch, setSelectedBranch] = useState('all');
  const [branches, setBranches] = useState([]);
  const [alertCount, setAlertCount] = useState(0);

  useEffect(() => {
    if (!user) return;
    apiRequest('/branches')
      .then((res) => setBranches(res.branches || []))
      .catch(() => {});
    apiRequest('/alerts?branch_id=all')
      .then((res) => setAlertCount(res.unacknowledged_count || 0))
      .catch(() => {});
  }, [user]);

  if (loading) {
    return <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">Authenticating MediStock AI...</div>;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return (
    <Routes>
      <Route
        element={
          <Layout
            selectedBranch={selectedBranch}
            setSelectedBranch={setSelectedBranch}
            branches={branches}
            alertCount={alertCount}
          />
        }
      >
        <Route path="/" element={<DashboardPage selectedBranch={selectedBranch} />} />
        <Route path="/inventory" element={<InventoryPage selectedBranch={selectedBranch} branches={branches} />} />
        <Route path="/scanner" element={<ScannerPage selectedBranch={selectedBranch} branches={branches} />} />
        <Route path="/billing" element={<BillingPage selectedBranch={selectedBranch} />} />
        <Route path="/forecasting" element={<ForecastingPage selectedBranch={selectedBranch} />} />
        <Route path="/expiry-risk" element={<ExpiryRiskPage selectedBranch={selectedBranch} />} />
        <Route path="/recommendations" element={<RecommendationsPage selectedBranch={selectedBranch} />} />
        <Route path="/redistribution" element={<RedistributionPage branches={branches} />} />
        <Route path="/suppliers" element={<SuppliersPage branches={branches} />} />
        <Route path="/alerts" element={<AlertsPage selectedBranch={selectedBranch} onAlertsUpdated={setAlertCount} />} />
        <Route path="/reports" element={<ReportsPage selectedBranch={selectedBranch} />} />
        <Route path="/model-performance" element={<ModelPerformancePage selectedBranch={selectedBranch} />} />
        <Route path="/settings" element={<SettingsPage branches={branches} />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/*" element={<ProtectedShell />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}
