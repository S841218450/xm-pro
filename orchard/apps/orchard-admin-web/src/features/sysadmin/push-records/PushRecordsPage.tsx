import { Card, Table } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";

import block from "@/features/workbench/page-blocks.module.scss";

import { pushRecords, type PushRecordItem } from "../mock";

const LEVEL_CHIP: Record<PushRecordItem["level"], string> = {
  P0: block.chipRed ?? "",
  P1: block.chipAmber ?? "",
  P2: block.chipGray ?? "",
};

const columns: TableProps<PushRecordItem>["columns"] = [
  { title: "时间", dataIndex: "time", width: 120 },
  { title: "类型", dataIndex: "type", width: 80 },
  {
    title: "级别",
    dataIndex: "level",
    width: 70,
    render: (_: unknown, r: PushRecordItem) => (
      <span className={`${block.chip} ${LEVEL_CHIP[r.level]}`}>{r.level}</span>
    ),
  },
  { title: "渠道", dataIndex: "channel", width: 90 },
  {
    title: "状态",
    dataIndex: "status",
    width: 80,
    render: (v: PushRecordItem["status"]) => (
      <span className={`${block.chip} ${v === "成功" ? block.chipGreen : block.chipRed}`}>{v}</span>
    ),
  },
  { title: "内容摘要", dataIndex: "content" },
];

/** 系统管理 · 推送记录：告警/日报推送历史。mock 数据。 */
export function PushRecordsPage() {
  return (
    <Card title="推送记录">
      <Table rowKey="id" size="small" columns={columns} data={pushRecords} pagination={false} />
    </Card>
  );
}
