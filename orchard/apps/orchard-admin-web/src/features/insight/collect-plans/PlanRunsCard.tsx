import { Button, Card, Empty, Select, Space, Table, Tag } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import dayjs from "dayjs";
import { RefreshCw } from "lucide-react";

import { RUN_PAGE_SIZE, RUN_STATUS_META, RUN_STATUS_OPTIONS, statsText } from "./collectPlansMeta";
import type { PlanOut, RunOut } from "./types";

const runColumns: TableProps<RunOut>["columns"] = [
  {
    title: "创建时间",
    dataIndex: "created_at",
    width: 170,
    render: (value: string) => dayjs(value).format("YYYY-MM-DD HH:mm:ss"),
  },
  {
    title: "状态",
    dataIndex: "status",
    width: 100,
    render: (value: string) => {
      const meta = RUN_STATUS_META[value] ?? { label: value, color: "gray" };
      return (
        <Tag size="small" color={meta.color}>
          {meta.label}
        </Tag>
      );
    },
  },
  { title: "采集器", dataIndex: "scope_key", width: 160, render: (value: string | null) => value ?? "-" },
  { title: "尝试次数", dataIndex: "attempts", width: 100 },
  {
    title: "统计",
    render: (_: unknown, record: RunOut) => statsText(record),
  },
  {
    title: "错误",
    dataIndex: "error",
    render: (value: string | null) => value ?? "-",
  },
];

interface PlanRunsCardProps {
  planOptions: PlanOut[];
  runPlanId: string;
  runStatus: string;
  runPage: number;
  runsTotal: number;
  runsLoading: boolean;
  mergedRuns: RunOut[];
  onPlanChange: (value: string) => void;
  onStatusChange: (value: string) => void;
  onRefresh: () => void;
  onRowClick: (record: RunOut) => void;
  onPageChange: (page: number) => void;
}

/** 执行记录卡片：计划/状态筛选 + 运行列表（行点击进入时间线抽屉）。 */
export function PlanRunsCard({
  planOptions,
  runPlanId,
  runStatus,
  runPage,
  runsTotal,
  runsLoading,
  mergedRuns,
  onPlanChange,
  onStatusChange,
  onRefresh,
  onRowClick,
  onPageChange,
}: PlanRunsCardProps) {
  return (
    <Card
      title="执行记录"
      extra={
        <Space size="small">
          <Select
            placeholder="全部计划"
            style={{ width: 200 }}
            value={runPlanId === "" ? undefined : runPlanId}
            options={planOptions.map((plan) => ({
              label: plan.name,
              value: plan.id,
            }))}
            onChange={(value: string) => onPlanChange(value)}
            allowClear
            onClear={() => onPlanChange("")}
          />
          <Select
            placeholder="全部状态"
            style={{ width: 130 }}
            value={runStatus}
            options={RUN_STATUS_OPTIONS}
            onChange={(value: string) => onStatusChange(value)}
          />
          <Button size="small" icon={<RefreshCw size={14} />} onClick={onRefresh}>
            刷新
          </Button>
        </Space>
      }
    >
      <Table
        rowKey="id"
        size="small"
        loading={runsLoading}
        columns={runColumns}
        data={mergedRuns}
        noDataElement={<Empty description="暂无执行记录" />}
        onRow={(record: RunOut) => ({
          onClick: () => onRowClick(record),
        })}
        pagination={{
          current: runPage,
          pageSize: RUN_PAGE_SIZE,
          total: runsTotal,
          showTotal: true,
          onChange: (nextPage) => onPageChange(nextPage),
        }}
      />
    </Card>
  );
}
