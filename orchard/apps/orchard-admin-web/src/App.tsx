import { BrowserRouter, Route, Routes } from "react-router";

import { AppLayout } from "@/components/AppLayout/AppLayout";
import { NotFoundPage } from "@/components/NotFoundPage";
import { LoginPage } from "@/features/auth/login/LoginPage";
import { RequireAuth } from "@/features/auth/RequireAuth";
import { DashboardPage } from "@/features/dashboard/DashboardPage";
import { FarmListPage } from "@/features/masterdata/farms/FarmListPage";
import { PlotListPage } from "@/features/masterdata/plots/PlotListPage";
import { VarietyListPage } from "@/features/masterdata/varieties/VarietyListPage";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          element={
            <RequireAuth>
              <AppLayout />
            </RequireAuth>
          }
        >
          <Route path="/" element={<DashboardPage />} />
          <Route path="/masterdata/farms" element={<FarmListPage />} />
          <Route path="/masterdata/plots" element={<PlotListPage />} />
          <Route path="/masterdata/varieties" element={<VarietyListPage />} />
        </Route>
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </BrowserRouter>
  );
}