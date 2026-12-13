import { Button, Table } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { Plus } from "lucide-react";

import { useArcoFeedback } from "@/components/arco-feedback";
import { KpiStrip, PanelCard } from "@/components/ui";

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
    dataIndex: "amount",
    width: 120,
    render: (_: unknown, r: SalesLedgerItem) =>
      (r.quantityKg * r.unitPrice).toLocaleString("zh-CN", { maximumFractionDigits: 2 }),
  },
];

/** 生产经营 · 销售台账：订单+客户记录簿（砍薄版，无支付/库存联动）。mock 数据。 */
export function SalesLedgerPage() {
  const { message } = useArcoFeedback();
  const monthTotal = salesRecords.reduce((s, r) => s + r.quantityKg * r.unitPrice, 0);
  const monthKg = salesRecords.reduce((s, r) => s + r.quantityKg, 0);

  return (
    <div className={styles.page}>
      <KpiStrip
        items={[
          { label: "本月销售额", value: `¥ ${monthTotal.toLocaleString("zh-CN", { maximumFractionDigits: 0 })}` },
          { label: "本月订单数", value: salesRecords.length, unit: "单" },
          { label: "本月均价", value: `¥ ${(monthTotal / monthKg).toFixed(2)}`, sub: `合计 ${monthKg.toLocaleString()} kg` },
        ]}
      />

      <PanelCard
        title="销售记录"
        extra={
          <Button
            type="primary"
            size="small"
            shape="round"
            icon={<Plus size={13} />}
            onClick={() => message.info?.("新建记录表单骨架 · 后端销售模块落地后接入")}
          >
            新建记录
          </Button>
        }
      >
        <Table rowKey="id" size="small" columns={columns} data={salesRecords} pagination={false} />
      </PanelCard>
    </div>
  );
}
