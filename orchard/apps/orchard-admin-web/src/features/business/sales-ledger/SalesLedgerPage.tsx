import { Button, Card, Table } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { Plus } from "lucide-react";

import { useArcoFeedback } from "@/components/arco-feedback";

import { salesRecords, type SalesLedgerItem } from "../mock";
import styles from "./SalesLedgerPage.module.scss";

const columns: TableProps<SalesLedgerItem>["columns"] = [
  { title: "日期", dataIndex: "date", width: 110 },
  { title: "客户", dataIndex: "customer" },
  { title: "品项", dataIndex: "item", width: 160 },
  {
    title: "数量（kg）",
    dataIndex: "quantityKg",
    width: 100,
    render: (v: number) => v.toLocaleString(),
  },
  {
    title: "单价（元/kg）",
    dataIndex: "unitPrice",
    width: 110,
    render: (v: number) => v.toFixed(2),
  },
  {
    title: "金额（元）",
    dataIndex: "unitPrice",
    width: 120,
    render: (_: unknown, r: SalesLedgerItem) =>
      (r.quantityKg * r.unitPrice).toLocaleString("zh-CN", { maximumFractionDigits: 2 }),
  },
];

/** 生产经营 · 销售台账：订单+客户记录簿（砍薄版，无支付/库存联动）。mock 数据。 */
export function SalesLedgerPage() {
  const { message } = useArcoFeedback();
  const monthTotal = salesRecords.reduce((s, r) => s + r.quantityKg * r.unitPrice, 0);

  return (
    <div className={styles.page}>
      <div className={styles.kpiRow}>
        <Card className={styles.kpiCard}>
          <div className={styles.kpiLabel}>本月销售额</div>
          <div className={styles.kpiValue}>¥ {monthTotal.toLocaleString("zh-CN", { maximumFractionDigits: 0 })}</div>
        </Card>
        <Card className={styles.kpiCard}>
          <div className={styles.kpiLabel}>本月订单数</div>
          <div className={styles.kpiValue}>{salesRecords.length}<small> 单</small></div>
        </Card>
        <Card className={styles.kpiCard}>
          <div className={styles.kpiLabel}>本月均价</div>
          <div className={styles.kpiValue}>
            ¥ {(monthTotal / salesRecords.reduce((s, r) => s + r.quantityKg, 0)).toFixed(2)}
          </div>
        </Card>
      </div>

      <Card
        title="销售记录"
        extra={
          <Button
            type="primary"
            size="small"
            icon={<Plus size={13} />}
            onClick={() => message.info?.("新建记录表单骨架 · 后端销售模块落地后接入")}
          >
            新建记录
          </Button>
        }
      >
        <Table rowKey="id" size="small" columns={columns} data={salesRecords} pagination={false} />
      </Card>
    </div>
  );
}
