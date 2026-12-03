import { Button, Card, Table } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { Plus } from "lucide-react";

import { useArcoFeedback } from "@/components/arco-feedback";
import block from "@/features/workbench/page-blocks.module.scss";

import { harvestBatches, type HarvestBatchItem } from "../mock";
import styles from "./HarvestsPage.module.scss";

const columns: TableProps<HarvestBatchItem>["columns"] = [
  { title: "批次号", dataIndex: "batchNo", width: 120 },
  { title: "地块", dataIndex: "plot", width: 110 },
  { title: "品种", dataIndex: "variety", width: 90 },
  { title: "日期", dataIndex: "date", width: 110 },
  {
    title: "重量（kg）",
    dataIndex: "weightKg",
    width: 100,
    render: (v: number) => v.toLocaleString(),
  },
  {
    title: "等级分布（A/B/C）",
    dataIndex: "gradeA",
    render: (_: unknown, r: HarvestBatchItem) => `${r.gradeA}% / ${r.gradeB}% / ${r.gradeC}%`,
  },
];

/** 生产经营 · 收获记录：批次表格（砍薄版：批次+分级称重）。mock 数据。 */
export function HarvestsPage() {
  const { message } = useArcoFeedback();

  return (
    <div className={styles.page}>
      <Card
        title="采收批次"
        extra={
          <Button
            type="primary"
            size="small"
            icon={<Plus size={13} />}
            onClick={() => message.info?.("新建批次表单骨架 · 后端收获模块落地后接入")}
          >
            新建批次
          </Button>
        }
      >
        <Table rowKey="id" size="small" columns={columns} data={harvestBatches} pagination={false} />
        <div className={styles.sumRow}>
          <span className={`${block.chip} ${block.chipGray}`}>
            合计 {harvestBatches.reduce((s, b) => s + b.weightKg, 0).toLocaleString()} kg · {harvestBatches.length} 批
          </span>
        </div>
      </Card>
    </div>
  );
}
