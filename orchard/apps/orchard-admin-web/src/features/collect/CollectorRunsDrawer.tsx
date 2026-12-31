import { Button, Drawer, Table } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import { useState } from "react";

import { formatTime } from "@orchard/shared/time";

import { StatusPill, type PillTone } from "@/components/ui";
import { RunTimelineDrawer } from "@/features/insight/collect-plans/RunTimelineDrawer";
import { listRuns } from "@/features/insight/collect-plans/services";
import type { RunOut } from "@/features/insight/collect-plans/types";

import styles from "./collect.module.scss";

const RUN_LABEL: Record<string, string> = {
  pending: "排队中",
  running: "运行中",
  succeeded: "成功",
  partial_failed: "部分成功",
  failed: "失败",
  canceled: "已取消",
};

const RUN_TONE: Record<string, PillTone> = {
  pending: "neutral",
  running: "primary",
  succeeded: "success",
  partial_failed: "warning",
  failed: "danger",
  canceled: "neutral",
};

interface CollectorRunsDrawerProps {
  collectorCode: string;
  collectorName: string;
  onClose: () => void;
}

/** 单个采集器的最近执行明细：从最近 100 条运行里按 scope_key 过滤。 */
export function CollectorRunsDrawer({
  collectorCode,
  collectorName,
  onClose,
}: CollectorRunsDrawerProps) {
  const [detailId, setDetailId] = useState<string | null>(null);
  const { data, loading } = useRequest(() => listRuns({ page: 1, page_size: 100 }));

  const rows = (data?.list ?? [])
    .filter((run) => run.scope_key === collectorCode)
    .slice(0, 20);

  const columns: TableProps<RunOut>["columns"] = [
    {
      title: "任务号",
      dataIndex: "id",
      width: 132,
      render: (value: string) => <span className={styles.mono}>{value}</span>,
    },
    {
      title: "状态",
      dataIndex: "status",
      width: 90,
      render: (value: string) => (
        <StatusPill tone={RUN_TONE[value] ?? "neutral"} dot>
          {RUN_LABEL[value] ?? value}
        </StatusPill>
      ),
    },
    {
      title: "抓取 / 新增 / 落库",
      dataIndex: "stats",
      width: 150,
      render: (_: unknown, run: RunOut) => {
        const stats = run.stats;
        return `${stats?.fetched ?? 0} / ${stats?.new ?? 0} / ${stats?.persisted ?? 0}`;
      },
    },
    {
      title: "入队时间",
      dataIndex: "created_at",
      width: 116,
      render: (value: string) => formatTime(value, "MM-DD HH:mm"),
    },
    {
      title: "操作",
      dataIndex: "op",
      width: 70,
      render: (_: unknown, run: RunOut) => (
        <Button size="mini" onClick={() => setDetailId(run.id)}>
          详情
        </Button>
      ),
    },
  ];

  return (
    <>
      <Drawer
        visible
        width={760}
        title={`执行明细 · ${collectorName}`}
        footer={null}
        focusLock
        onCancel={onClose}
      >
        <p className={styles.wizardNote}>
          展示最近 100 条运行记录中该采集器（{collectorCode}）的最近 20 条；
          点击「详情」查看事件时间线、关键词进度、原始行与过滤统计。
        </p>
        <Table
          rowKey="id"
          size="small"
          loading={loading}
          columns={columns}
          data={rows}
          pagination={false}
        />
      </Drawer>
      <RunTimelineDrawer
        key={detailId ?? "collector-run-none"}
        runId={detailId}
        onClose={() => setDetailId(null)}
      />
    </>
  );
}
