import {
  Button,
  Drawer,
  Form,
  Input,
  InputNumber,
  Select,
  Space,
} from "@arco-design/web-react";
import dayjs from "dayjs";
import { CircleCheck, CircleSlash, HandCoins, Plus, Wallet } from "lucide-react";
import { useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";
import { MetricCard, MetricGrid, PanelCard } from "@/components/ui";

import {
  SALES_CHANNEL_LABEL,
  SETTLE_METHOD_LABEL,
  salesOrders,
  type SalesChannel,
  type SalesOrderItem,
  type SettleMethod,
} from "../mock";
import { formatMoney, orderAmount } from "../utils";
import { SalesOrderCard } from "./SalesOrderCard";
import styles from "./SalesLedgerPage.module.scss";

const CHANNEL_OPTIONS = (Object.keys(SALES_CHANNEL_LABEL) as SalesChannel[]).map((value) => ({
  label: SALES_CHANNEL_LABEL[value],
  value,
}));

const SETTLE_OPTIONS = (Object.keys(SETTLE_METHOD_LABEL) as SettleMethod[]).map((value) => ({
  label: SETTLE_METHOD_LABEL[value],
  value,
}));

interface OrderFormValues {
  customer: string;
  channel: SalesChannel;
  occurredAt: string;
  itemName: string;
  grade: string;
  qtyKg: number;
  unitPrice: number;
  settleMethod: SettleMethod;
  remark?: string;
}

/** 生产经营 · 销售台账：纸单卡片列表；更正走「作废 + 重开」，不联动支付/发货/库存（mock）。 */
export function SalesLedgerPage() {
  const { message, modal } = useArcoFeedback();
  const [orders, setOrders] = useState<SalesOrderItem[]>(salesOrders);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [drawerMode, setDrawerMode] = useState<"create" | "reopen">("create");
  const [form] = Form.useForm<OrderFormValues>();

  const activeOrders = orders.filter((order) => order.status !== "canceled");
  const activeAmount = activeOrders.reduce((sum, order) => sum + orderAmount(order), 0);
  const settledAmount = orders
    .filter((order) => order.status === "settled")
    .reduce((sum, order) => sum + orderAmount(order), 0);
  const pendingAmount = orders
    .filter((order) => order.status === "recorded")
    .reduce((sum, order) => sum + orderAmount(order), 0);
  const canceledCount = orders.filter((order) => order.status === "canceled").length;

  function openCreate() {
    setDrawerMode("create");
    form.resetFields();
    form.setFieldsValue({
      channel: "wholesale",
      settleMethod: "transfer",
      occurredAt: dayjs().format("YYYY-MM-DD"),
      qtyKg: 100,
      unitPrice: 4.8,
    });
    setDrawerOpen(true);
  }

  function openReopen(order: SalesOrderItem) {
    const item = order.items[0];
    setDrawerMode("reopen");
    form.resetFields();
    form.setFieldsValue({
      customer: order.customer,
      channel: order.channel,
      occurredAt: dayjs().format("YYYY-MM-DD"),
      itemName: item?.itemName ?? "",
      grade: item?.grade ?? "",
      qtyKg: item?.qtyKg ?? 0,
      unitPrice: item?.unitPrice ?? 0,
      settleMethod: order.settleMethod,
      remark: order.remark ? `重开自 ${order.orderNo}：${order.remark}` : `重开自 ${order.orderNo}`,
    });
    setDrawerOpen(true);
  }

  async function submitOrder() {
    let values: OrderFormValues;
    try {
      values = await form.validate();
    } catch {
      return;
    }
    const date = dayjs(values.occurredAt);
    const order: SalesOrderItem = {
      id: `s-${Date.now()}`,
      orderNo: `XS-${date.format("YYYYMMDD")}-${String(orders.length + 1).padStart(2, "0")}`,
      customer: values.customer.trim(),
      channel: values.channel,
      occurredAt: values.occurredAt,
      items: [
        {
          itemName: values.itemName.trim(),
          grade: values.grade.trim(),
          qtyKg: values.qtyKg,
          unitPrice: values.unitPrice,
        },
      ],
      settleMethod: values.settleMethod,
      status: "recorded",
      remark: values.remark?.trim() || undefined,
    };
    setOrders((list) => [order, ...list]);
    setDrawerOpen(false);
    message.success?.(
      drawerMode === "reopen"
        ? "已重开为新记录（原记录保留为已作废）（mock）"
        : "销售记录已登记（mock）",
    );
  }

  function markSettled(order: SalesOrderItem) {
    setOrders((list) =>
      list.map((item) => (item.id === order.id ? { ...item, status: "settled" } : item)),
    );
    message.success?.(`「${order.orderNo}」已标记为已收款（mock，不对账）`);
  }

  function voidOrder(order: SalesOrderItem) {
    modal.confirm?.({
      title: "作废订单",
      content: `确认作废「${order.orderNo}」（${order.customer}）？原记录保留且不可恢复；更正请通过「重开」生成新记录。`,
      okText: "确认作废",
      okButtonProps: { status: "danger" },
      onOk: () => {
        setOrders((list) =>
          list.map((item) => (item.id === order.id ? { ...item, status: "canceled" } : item)),
        );
        message.success?.(`「${order.orderNo}」已作废（记录保留）`);
      },
    });
  }

  return (
    <div className={styles.page}>
      <MetricGrid>
        <MetricCard
          icon={<Wallet size={20} />}
          label="台账金额（不含作废）"
          value={`¥ ${formatMoney(activeAmount)}`}
          sub={`${activeOrders.length} 条有效记录`}
          tone="green"
        />
        <MetricCard
          icon={<CircleCheck size={20} />}
          label="已收款"
          value={`¥ ${formatMoney(settledAmount)}`}
          sub="只记手工状态，不对账"
          tone="green"
        />
        <MetricCard
          icon={<HandCoins size={20} />}
          label="待收款"
          value={`¥ ${formatMoney(pendingAmount)}`}
          sub="recorded 状态"
          tone="amber"
        />
        <MetricCard
          icon={<CircleSlash size={20} />}
          label="已作废"
          value={canceledCount}
          unit="条"
          sub="保留原记录，可重开"
          tone="red"
        />
      </MetricGrid>

      <PanelCard
        title="销售记录"
        extra={
          <Button type="primary" size="small" icon={<Plus size={13} />} onClick={openCreate}>
            新建记录
          </Button>
        }
      >
        <div className={styles.orderGrid}>
          {orders.map((order) => (
            <SalesOrderCard
              key={order.id}
              order={order}
              onSettle={markSettled}
              onVoid={voidOrder}
              onReopen={openReopen}
            />
          ))}
        </div>
        <div className={styles.footNote}>
          台账只记录，不联动支付、发货与库存；收款方式仅为文本字段。更正走「作废 + 重开」，不物理删除。
        </div>
      </PanelCard>

      <Drawer
        title={drawerMode === "reopen" ? "重开台账记录" : "新建销售记录"}
        visible={drawerOpen}
        width={480}
        onCancel={() => setDrawerOpen(false)}
        footer={
          <Space>
            <Button onClick={() => setDrawerOpen(false)}>取消</Button>
            <Button type="primary" onClick={submitOrder}>
              {drawerMode === "reopen" ? "确认重开" : "保存"}
            </Button>
          </Space>
        }
      >
        <Form form={form} layout="vertical">
          <Form.Item label="客户" field="customer" rules={[{ required: true, message: "请填写客户" }]}>
            <Input placeholder="如：南宁海吉星 · 陈记果行" maxLength={64} />
          </Form.Item>
          <div className={styles.formGrid}>
            <Form.Item label="渠道" field="channel" rules={[{ required: true, message: "请选择渠道" }]}>
              <Select options={CHANNEL_OPTIONS} />
            </Form.Item>
            <Form.Item label="日期" field="occurredAt" rules={[{ required: true, message: "请填写日期" }]}>
              <Input placeholder="YYYY-MM-DD" maxLength={16} />
            </Form.Item>
          </div>
          <div className={styles.formGrid}>
            <Form.Item label="品项" field="itemName" rules={[{ required: true, message: "请填写品项" }]}>
              <Input placeholder="如：红富士" maxLength={32} />
            </Form.Item>
            <Form.Item label="等级 / 规格" field="grade">
              <Input placeholder="如：80# 一级" maxLength={32} />
            </Form.Item>
          </div>
          <div className={styles.formGrid}>
            <Form.Item label="数量（kg）" field="qtyKg" rules={[{ required: true, message: "请填写数量" }]}>
              <InputNumber min={0.001} precision={3} />
            </Form.Item>
            <Form.Item label="单价（元/kg）" field="unitPrice" rules={[{ required: true, message: "请填写单价" }]}>
              <InputNumber min={0.01} precision={2} />
            </Form.Item>
          </div>
          <Form.Item label="收款方式" field="settleMethod" rules={[{ required: true, message: "请选择收款方式" }]}>
            <Select options={SETTLE_OPTIONS} />
          </Form.Item>
          <Form.Item label="备注" field="remark">
            <Input.TextArea placeholder="作废 / 重开原因等" maxLength={200} rows={3} />
          </Form.Item>
        </Form>
      </Drawer>
    </div>
  );
}
