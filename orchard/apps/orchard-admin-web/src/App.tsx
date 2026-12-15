import { BrowserRouter, Navigate, Route, Routes } from "react-router";

import { AppLayout } from "@/components/AppLayout/AppLayout";
import { NotFoundPage } from "@/components/NotFoundPage";
import { AssistantPage } from "@/features/assistant/AssistantPage";
import { HarvestsPage } from "@/features/business/harvests/HarvestsPage";
import { SalesLedgerPage } from "@/features/business/sales-ledger/SalesLedgerPage";
import { TasksPage } from "@/features/business/tasks/TasksPage";
import { LoginPage } from "@/features/auth/login/LoginPage";
import { RequireAuth } from "@/features/auth/RequireAuth";
import { CustomerListPage } from "@/features/masterdata/customers/CustomerListPage";
import { EmployeeListPage } from "@/features/masterdata/employees/EmployeeListPage";
import { FarmListPage } from "@/features/masterdata/farms/FarmListPage";
import { PlotListPage } from "@/features/masterdata/plots/PlotListPage";
import { VarietyListPage } from "@/features/masterdata/varieties/VarietyListPage";
import { WorkbenchPage as CollectWorkbenchPage } from "@/features/collect/WorkbenchPage";
import { ConfigCenterPage } from "@/features/collect/config-center/ConfigCenterPage";
import { RulesPage } from "@/features/collect/RulesPage";
import { SourcesPage } from "@/features/collect/SourcesPage";
import { TasksPage as CollectTasksPage } from "@/features/collect/TasksPage";
import { MarketDashboardPage } from "@/features/dashboards/market/MarketDashboardPage";
import { ProductionDashboardPage } from "@/features/dashboards/ProductionDashboardPage";
import { CollectPlansPage } from "@/features/insight/collect-plans/CollectPlansPage";
import { PolicyNewsPage } from "@/features/insight/policy-news/PolicyNewsPage";
import { PriceTrendPage } from "@/features/insight/PriceTrendPage";
import { AiConfigPage } from "@/features/sysadmin/ai-config/AiConfigPage";
import { AccountsPage } from "@/features/sysadmin/accounts/AccountsPage";
import { ParamsPage } from "@/features/sysadmin/params/ParamsPage";
import { PushCenterPage } from "@/features/sysadmin/push/PushCenterPage";
import { WorkbenchPage } from "@/features/workbench/WorkbenchPage";

// 生产构建 base=/orchard/，BASE_URL 带尾斜杠；去掉后作为 Router basename
const BASENAME = import.meta.env.BASE_URL.replace(/\/$/, "")

export default function App() {
  return (
    <BrowserRouter basename={BASENAME}>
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
          {/* ① 生产经营 */}
          <Route path="/masterdata/farms" element={<FarmListPage />} />
          <Route path="/masterdata/plots" element={<PlotListPage />} />
          <Route path="/masterdata/varieties" element={<VarietyListPage />} />
          <Route path="/masterdata/employees" element={<EmployeeListPage />} />
          <Route path="/masterdata/customers" element={<CustomerListPage />} />
          <Route path="/business/tasks" element={<TasksPage />} />
          <Route path="/business/harvests" element={<HarvestsPage />} />
          <Route path="/business/sales-ledger" element={<SalesLedgerPage />} />
          {/* ② 市场洞察 */}
          <Route path="/insight/prices" element={<PriceTrendPage />} />
          <Route path="/insight/policy-news" element={<PolicyNewsPage />} />
          <Route path="/insight/collect-plans" element={<CollectPlansPage />} />
          {/* ③ 采集管理 */}
          <Route path="/collect" element={<CollectWorkbenchPage />} />
          <Route path="/collect/sources" element={<SourcesPage />} />
          <Route path="/collect/rules" element={<RulesPage />} />
          <Route path="/collect/tasks" element={<CollectTasksPage />} />
          <Route path="/collect/config-center" element={<ConfigCenterPage />} />
          {/* ④ AI 助手 */}
          <Route path="/assistant" element={<AssistantPage />} />
          {/* ⑤ 数据展示 */}
          <Route path="/dashboards/production" element={<ProductionDashboardPage />} />
          <Route path="/dashboards/market" element={<MarketDashboardPage />} />
          {/* 旧采集监控路径重定向（已迁出数据展示组） */}
          <Route path="/dashboards/collect" element={<Navigate to="/collect" replace />} />
          {/* ⑥ 系统管理 */}
          <Route path="/sysadmin/accounts" element={<AccountsPage />} />
          <Route path="/sysadmin/params" element={<ParamsPage />} />
          <Route path="/sysadmin/ai-config" element={<AiConfigPage />} />
          <Route path="/sysadmin/push" element={<PushCenterPage />} />
          {/* 旧推送记录路径重定向，避免收藏/历史链接落到 404 */}
          <Route path="/sysadmin/push-records" element={<Navigate to="/sysadmin/push" replace />} />
        </Route>
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </BrowserRouter>
  );
}
