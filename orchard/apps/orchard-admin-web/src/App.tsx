import { BrowserRouter, Route, Routes } from "react-router";

import { AppLayout } from "@/components/AppLayout/AppLayout";
import { NotFoundPage } from "@/components/NotFoundPage";
import { AssistantPage } from "@/features/assistant/AssistantPage";
import { LoginPage } from "@/features/auth/login/LoginPage";
import { RequireAuth } from "@/features/auth/RequireAuth";
import { ProductionDashboardPage } from "@/features/dashboards/ProductionDashboardPage";
import { PriceTrendPage } from "@/features/insight/PriceTrendPage";
import { WorkbenchPage } from "@/features/workbench/WorkbenchPage";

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
          <Route path="/" element={<WorkbenchPage />} />
          <Route path="/insight/prices" element={<PriceTrendPage />} />
          <Route path="/assistant" element={<AssistantPage />} />
          <Route path="/dashboards/production" element={<ProductionDashboardPage />} />
        </Route>
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </BrowserRouter>
  );
}