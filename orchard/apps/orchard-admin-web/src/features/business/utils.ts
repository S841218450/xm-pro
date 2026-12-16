import type { HarvestBatchItem, HarvestGradeCode, SalesOrderItem } from "./mock";

/** 重量展示：最多 3 位小数（对齐 NUMERIC(12,3)）。 */
export function formatKg(value: number): string {
  return value.toLocaleString("zh-CN", { maximumFractionDigits: 3 });
}

export function gradeWeight(batch: HarvestBatchItem, grade: HarvestGradeCode): number {
  return batch.grades.find((item) => item.grade === grade)?.weightKg ?? 0;
}

/** 金额展示：固定 2 位小数（对齐 NUMERIC(12,2)）。 */
export function formatMoney(value: number): string {
  return value.toLocaleString("zh-CN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

export function orderAmount(order: SalesOrderItem): number {
  return order.items.reduce((sum, item) => sum + item.qtyKg * item.unitPrice, 0);
}

export function orderQty(order: SalesOrderItem): number {
  return order.items.reduce((sum, item) => sum + item.qtyKg, 0);
}
