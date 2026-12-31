import { Empty, Table, Tag } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import dayjs from "dayjs";

import { FAILURE_KIND_LABEL } from "./collectPlansMeta";
import type { RunEvent } from "./types";

const TRACE_STAGES = new Set(["request_started", "response_classified", "parse_completed"]);

const STAGE_LABEL: Record<string, string> = {
  request_started: "请求开始",
  response_classified: "响应分类",
  parse_completed: "解析完成",
};

function summary(event: RunEvent): string {
  const payload = event.payload ?? {};
  if (event.stage === "request_started") {
    return `${String(payload.host ?? "")} · ${String(payload.path_sha256 ?? "").slice(0, 8)}…`;
  }
  if (event.stage === "response_classified") {
    const outcome = payload.outcome === "ok" ? "成功" : "失败";
    const kind = payload.failure_kind ? String(payload.failure_kind) : "";
    return kind ? `${outcome} · ${FAILURE_KIND_LABEL[kind] ?? kind}` : outcome;
  }
  if (event.stage === "parse_completed") {
    return `候选 ${payload.candidates ?? 0} · 新 ${payload.new ?? 0} · 重复 ${payload.duplicate ?? 0} · 过滤 ${payload.filtered ?? 0}`;
  }
  return event.message;
}

/** C6 请求级诊断：从事件流里筛出三类 trace 事件（每 run 上限 64 条）。 */
export function RunDiagnostics({ events }: { events: RunEvent[] }) {
  const rows = events.filter((event) => TRACE_STAGES.has(event.stage));
  if (rows.length === 0) return <Empty description="暂无请求级诊断" />;
  const columns: TableProps<RunEvent>["columns"] = [
    {
      title: "时间",
      dataIndex: "created_at",
      width: 90,
      render: (value: string) => dayjs(value).format("HH:mm:ss"),
    },
    {
      title: "阶段",
      dataIndex: "stage",
      width: 110,
      render: (value: string) => <Tag size="small">{STAGE_LABEL[value] ?? value}</Tag>,
    },
    { title: "摘要", dataIndex: "payload", render: (_value, event) => summary(event) },
  ];
  return <Table rowKey="seq" size="small" columns={columns} data={rows} pagination={false} />;
}
