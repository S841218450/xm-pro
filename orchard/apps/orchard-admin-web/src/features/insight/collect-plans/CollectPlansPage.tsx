import { Button, Card, Empty, Input, Space, Table, Tag } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import dayjs from "dayjs";
import { Ban, History, Pencil, Play, Plus, RefreshCw } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useLocation } from "react-router";

import { useArcoFeedback } from "@/components/arco-feedback";

import styles from "./CollectPlansPage.module.scss";
import {
  MODE_LABEL,
  PAGE_SIZE,
  POLL_JITTER,
  POLL_MAX_DELAY,
  POLL_STEPS,
  RUN_PAGE_SIZE,
} from "./collectPlansMeta";
import { PlanFormDrawer } from "./PlanFormDrawer";
import { PlanRunsCard } from "./PlanRunsCard";
import { RunTimelineDrawer } from "./RunTimelineDrawer";
import {
  createPlan,
  disablePlan,
  getPlanDetail,
  listCollectors,
  listPlans,
  listRunStatuses,
  listRuns,
  triggerPlan,
  updatePlan,
} from "./services";
import type { PlanDetailOut, PlanIn, PlanOut, RunStatusItem } from "./types";

/** 市场洞察 · 采集计划：计划列表 + 新建/编辑抽屉 + 手动触发/停用 + 执行记录时间线。 */
export function CollectPlansPage() {
  const { message, modal } = useArcoFeedback();
  const [keyword, setKeyword] = useState("");
  const [page, setPage] = useState(1);
  const [formOpen, setFormOpen] = useState(false);
  const [editingPlan, setEditingPlan] = useState<PlanDetailOut | null>(null);
  const [formKey, setFormKey] = useState(0);
  const [runPlanId, setRunPlanId] = useState("");
  const [runStatus, setRunStatus] = useState("");
  const [runPage, setRunPage] = useState(1);
  const [runDetailId, setRunDetailId] = useState<string | null>(null);

  const { data, loading, refresh: refreshPlans } = useRequest(
    () => listPlans({ page, page_size: PAGE_SIZE, keyword }),
    { refreshDeps: [page, keyword] },
  );

  const { data: collectors, loading: collectorsLoading } = useRequest(listCollectors);

  const { data: planOptions, refresh: refreshPlanOptions } = useRequest(() =>
    listPlans({ page: 1, page_size: 100 }),
  );

  const { data: runs, loading: runsLoading, refresh: refreshRuns } = useRequest(
    () =>
      listRuns({
        plan_id: runPlanId || undefined,
        status: runStatus || undefined,
        page: runPage,
        page_size: RUN_PAGE_SIZE,
      }),
    { refreshDeps: [runPlanId, runStatus, runPage] },
  );

  // 列表状态反馈：只在有进行中任务时轮询「批量状态」，不全表轮询
  const runRows = useMemo(() => runs?.list ?? [], [runs]);
  const activeIds = useMemo(
    () =>
      runRows
        .filter((row) => row.status === "pending" || row.status === "running")
        .map((row) => row.id),
    [runRows],
  );
  const activeKey = activeIds.join(",");
  // 分段退避：短任务 3s 够快，长任务（采集分钟级）没必要 3s 打一次；失败跳档更快。
  // 档位带上 activeKey：活动集合一变就自动回到第一档（纯派生，不用 effect 重置）。
  const [poll, setPoll] = useState<{ key: string; step: number }>({
    key: activeKey,
    step: 0,
  });
  const pollStep = poll.key === activeKey ? poll.step : 0;
  const pollDelay =
    POLL_STEPS[Math.min(pollStep, POLL_STEPS.length - 1)] ?? POLL_MAX_DELAY;
  // 保活隐藏时停止轮询：仅本页路由激活（标签在位）才续轮，切回自动恢复
  const location = useLocation();
  const routeActive = location.pathname === "/insight/collect-plans";
  // 卸载/切页时中止在飞的轮询请求（否则请求继续跑，白占连接）
  const pollAbort = useRef<AbortController | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    pollAbort.current = controller;
    return () => {
      controller.abort();
      pollAbort.current = null;
    };
  }, []);
  const { data: liveStatuses } = useRequest(
    () => listRunStatuses(activeIds, pollAbort.current?.signal),
    {
    refreshDeps: [activeKey, routeActive],
    // 抖动 ±15%：多标签页/多会话不会在同一秒一起打接口
    pollingInterval:
      routeActive && activeIds.length > 0
        ? Math.round(pollDelay * POLL_JITTER)
        : undefined,
    pollingWhenHidden: false,
    onSuccess: () =>
      setPoll((prev) => ({
        key: activeKey,
        step: (prev.key === activeKey ? prev.step : 0) + 1,
      })),
    onError: () =>
      setPoll((prev) => ({
        key: activeKey,
        step: Math.min((prev.key === activeKey ? prev.step : 0) + 2, POLL_STEPS.length - 1),
      })),
    },
  );
  const statusById = useMemo<Map<string, RunStatusItem>>(
    () => new Map((liveStatuses ?? []).map((item) => [item.id, item])),
    [liveStatuses],
  );
  // 全部进入终态时刷新一次整表，把 stats 补上
  const prevActive = useRef<string[]>([]);
  useEffect(() => {
    if (prevActive.current.length > 0 && activeIds.length === 0) {
      refreshRuns();
    }
    prevActive.current = activeIds;
  }, [activeIds, refreshRuns]);
  const mergedRuns = useMemo(
    () =>
      runRows.map((row) => {
        const live = statusById.get(row.id);
        return live
          ? { ...row, status: live.status, attempts: live.attempts, finished_at: live.finished_at }
          : row;
      }),
    [runRows, statusById],
  );

  const { runAsync: fetchDetail } = useRequest(getPlanDetail, { manual: true });
  // 手动触发：用 useRequest 的 loading 防连点（幂等键按请求生成，挡不住双击）
  const { loading: triggering, runAsync: runTrigger } = useRequest(triggerPlan, {
    manual: true,
  });

  function openCreate() {
    setEditingPlan(null);
    setFormKey((prev) => prev + 1);
    setFormOpen(true);
  }

  async function openEdit(record: PlanOut) {
    try {
      const detail = await fetchDetail(record.id);
      setEditingPlan(detail);
      setFormKey((prev) => prev + 1);
      setFormOpen(true);
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "加载计划详情失败");
    }
  }

  async function handleSave(payload: PlanIn) {
    try {
      if (editingPlan) {
        await updatePlan(editingPlan.id, payload);
        message.success?.("采集计划已更新");
      } else {
        await createPlan(payload);
        message.success?.("采集计划已创建");
      }
      setFormOpen(false);
      refreshPlans();
      refreshPlanOptions();
      refreshRuns();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "保存失败");
    }
  }

  async function handleTrigger(record: PlanOut) {
    if (triggering) return; // 双击保护：请求在飞时忽略
    try {
      const result = await runTrigger(record.id);
      message.success?.(`已入队 ${result.run_ids.length} 条采集任务`);
      if (result.skipped.length > 0) {
        message.warning?.(`平台冷却中已跳过：${result.skipped.join("、")}`);
      }
      refreshRuns();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "触发失败");
    }
  }

  function confirmDisable(record: PlanOut) {
    modal.confirm?.({
      title: "停用采集计划",
      content: `确认停用「${record.name}」？停用后不再自动调度，历史执行记录保留。`,
      okText: "停用",
      okButtonProps: { status: "danger" },
      onOk: async () => {
        try {
          await disablePlan(record.id);
          message.success?.("已停用");
          refreshPlans();
          refreshPlanOptions();
        } catch (error) {
          message.error?.(error instanceof Error ? error.message : "停用失败");
        }
      },
    });
  }

  function focusRuns(record: PlanOut) {
    setRunPlanId(record.id);
    setRunPage(1);
    document.getElementById("collect-plan-runs")?.scrollIntoView({ behavior: "smooth" });
  }

  const columns: TableProps<PlanOut>["columns"] = [
    { title: "名称", dataIndex: "name" },
    {
      title: "模式",
      dataIndex: "mode",
      width: 100,
      render: (value: string) => MODE_LABEL[value] ?? value,
    },
    { title: "采集器数", dataIndex: "subtask_count", width: 100 },
    {
      title: "状态",
      dataIndex: "enabled",
      width: 90,
      render: (value: boolean) => (
        <Tag size="small" color={value ? "green" : "gray"}>
          {value ? "启用" : "停用"}
        </Tag>
      ),
    },
    {
      title: "窗口",
      width: 130,
      render: (_: unknown, record: PlanOut) => `${record.window_from}–${record.window_to}`,
    },
    {
      title: "更新时间",
      dataIndex: "updated_at",
      width: 170,
      render: (value: string) => dayjs(value).format("YYYY-MM-DD HH:mm"),
    },
    {
      title: "操作",
      width: 300,
      render: (_: unknown, record: PlanOut) => (
        <Space size="small">
          <Button
            type="text"
            size="small"
            icon={<Pencil size={14} />}
            onClick={() => void openEdit(record)}
          >
            编辑
          </Button>
          <Button
            type="text"
            size="small"
            icon={<Play size={14} />}
            disabled={!record.enabled}
            onClick={() => void handleTrigger(record)}
            loading={triggering}
          >
            触发
          </Button>
          <Button
            type="text"
            size="small"
            icon={<History size={14} />}
            onClick={() => focusRuns(record)}
          >
            执行记录
          </Button>
          <Button
            type="text"
            size="small"
            status="danger"
            icon={<Ban size={14} />}
            disabled={!record.enabled}
            onClick={() => confirmDisable(record)}
          >
            停用
          </Button>
        </Space>
      ),
    },
  ];

  return (
    <div className={styles.page}>
      <Card>
        <div className={styles.toolbar}>
          <Input.Search
            allowClear
            placeholder="按计划名称搜索"
            style={{ width: 260 }}
            onSearch={(value) => {
              setPage(1);
              setKeyword(value.trim());
            }}
          />
          <span className={styles.spacer} />
          <Button icon={<RefreshCw size={14} />} onClick={refreshPlans}>
            刷新
          </Button>
          <Button type="primary" icon={<Plus size={14} />} onClick={openCreate}>
            新建计划
          </Button>
        </div>
      </Card>

      <Card>
        <Table
          rowKey="id"
          loading={loading}
          columns={columns}
          data={data?.list ?? []}
          noDataElement={<Empty description="暂无采集计划" />}
          pagination={{
            current: page,
            pageSize: PAGE_SIZE,
            total: data?.total ?? 0,
            showTotal: true,
            onChange: (nextPage) => setPage(nextPage),
          }}
        />
      </Card>

      <div id="collect-plan-runs">
        <PlanRunsCard
          planOptions={planOptions?.list ?? []}
          runPlanId={runPlanId}
          runStatus={runStatus}
          runPage={runPage}
          runsTotal={runs?.total ?? 0}
          runsLoading={runsLoading}
          mergedRuns={mergedRuns}
          onPlanChange={(value) => {
            setRunPlanId(value);
            setRunPage(1);
          }}
          onStatusChange={(value) => {
            setRunStatus(value);
            setRunPage(1);
          }}
          onRefresh={refreshRuns}
          onRowClick={(record) => setRunDetailId(record.id)}
          onPageChange={setRunPage}
        />
      </div>

      <PlanFormDrawer
        key={formKey}
        visible={formOpen}
        plan={editingPlan}
        collectors={collectors ?? []}
        collectorsLoading={collectorsLoading}
        onClose={() => setFormOpen(false)}
        onSubmit={handleSave}
      />

      <RunTimelineDrawer
        key={runDetailId ?? "run-none"}
        runId={runDetailId}
        onClose={() => setRunDetailId(null)}
      />
    </div>
  );
}
