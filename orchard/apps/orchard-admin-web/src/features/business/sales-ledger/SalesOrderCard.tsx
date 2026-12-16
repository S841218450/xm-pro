import { Button, Space } from "@arco-design/web-react";
import {
  ArrowLeftRight,
  Banknote,
  CalendarDays,
  HandCoins,
  ReceiptText,
  RotateCcw,
  Store,
} from "lucide-react";

import { StatusPill, type PillTone } from "@/components/ui";

import { BusinessCard } from "../components/BusinessCard";

import {
  SALES_CHANNEL_LABEL,
  SALES_STATUS_LABEL,
  SETTLE_METHOD_LABEL,
  type SalesOrderItem,
  type SalesStatus,
  type SettleMethod,
} from "../mock";
import { formatMoney, orderAmount, orderQty } from "../utils";
import styles from "./SalesLedgerPage.module.scss";

const STATUS_TONE: Record<SalesStatus, PillTone> = {
  recorded: "warning",
  settled: "success",
  canceled: "danger",
};

const SETTLE_ICON: Record<SettleMethod, typeof Banknote> = {
  cash: Banknote,
  transfer: ArrowLeftRight,
  credit: HandCoins,
};

/** 销售台账卡片：纸单样式 + 客户/渠道 + 金额 + 作废印章；更正走「作废 + 重开」。 */
export function SalesOrderCard({
  order,
  onSettle,
  onVoid,
  onReopen,
}: {
  order: SalesOrderItem;
  onSettle: (order: SalesOrderItem) => void;
  onVoid: (order: SalesOrderItem) => void;
  onReopen: (order: SalesOrderItem) => void;
}) {
  const SettleIcon = SETTLE_ICON[order.settleMethod];
  return (
    <BusinessCard
      className={`${styles.orderCard} ${order.status === "canceled" ? styles.orderCanceled : ""}`}
    >
      {order.status === "canceled" && (
        <span className={styles.voidStamp} aria-hidden>
          已作废
        </span>
      )}

      <header className={styles.orderHead}>
        <span className={styles.orderNo}>
          <ReceiptText size={14} />
          {order.orderNo}
        </span>
        <StatusPill tone={STATUS_TONE[order.status]}>
          {SALES_STATUS_LABEL[order.status]}
        </StatusPill>
      </header>

      <div className={styles.orderCustomer}>
        <Store size={14} />
        <b>{order.customer}</b>
        <span className={styles.channelTag}>{SALES_CHANNEL_LABEL[order.channel]}</span>
      </div>

      <div className={styles.orderMetaLine}>
        <span>
          <CalendarDays size={13} />
          {order.occurredAt}
        </span>
        <span>
          <SettleIcon size={13} />
          {SETTLE_METHOD_LABEL[order.settleMethod]}
        </span>
      </div>

      <div className={styles.orderItems}>
        {order.items.map((item, index) => (
          <div key={`${item.itemName}-${index}`} className={styles.orderItemRow}>
            <span className={styles.itemName}>
              {item.itemName} <small>{item.grade}</small>
            </span>
            <span className={styles.itemQty}>
              {item.qtyKg.toLocaleString()} kg × ¥{item.unitPrice.toFixed(2)}
            </span>
          </div>
        ))}
      </div>

      <div className={styles.orderAmount}>
        <small>合计 {orderQty(order).toLocaleString()} kg</small>
        <b>¥ {formatMoney(orderAmount(order))}</b>
      </div>

      {order.remark && <p className={styles.orderRemark}>{order.remark}</p>}

      <footer className={styles.orderFoot}>
        <Space size="mini">
          {order.status === "recorded" && (
            <Button size="mini" shape="round" type="primary" onClick={() => onSettle(order)}>
              标记收款
            </Button>
          )}
          {order.status !== "canceled" ? (
            <Button size="mini" status="danger" onClick={() => onVoid(order)}>
              作废
            </Button>
          ) : (
            <Button
              size="mini"
              shape="round"
              icon={<RotateCcw size={12} />}
              onClick={() => onReopen(order)}
            >
              重开
            </Button>
          )}
        </Space>
        <span className={styles.orderFootHint}>只记录，不联动支付/发货/库存</span>
      </footer>
    </BusinessCard>
  );
}
