import {
  HARVEST_GRADE_LABEL,
  type HarvestGradeCode,
  type HarvestGradeItem,
} from "../mock";
import styles from "./business-components.module.scss";

const GRADE_ORDER: HarvestGradeCode[] = ["special", "first", "second", "reject"];

const SEG_CLASS: Record<HarvestGradeCode, string> = {
  special: styles.gradeSpecial ?? "",
  first: styles.gradeFirst ?? "",
  second: styles.gradeSecond ?? "",
  reject: styles.gradeReject ?? "",
};

function formatKg(value: number): string {
  return value.toLocaleString("zh-CN", { maximumFractionDigits: 1 });
}

/** 分级条：把特级/一级/二级/次果的重量占比画成饱满堆叠条 + 图例，替代纯数字表格。 */
export function GradeBar({
  grades,
  totalWeightKg,
}: {
  grades: HarvestGradeItem[];
  totalWeightKg: number;
}) {
  const weightOf = new Map(grades.map((item) => [item.grade, item.weightKg]));
  const total =
    totalWeightKg > 0
      ? totalWeightKg
      : grades.reduce((sum, item) => sum + item.weightKg, 0);
  const accounted = grades.reduce((sum, item) => sum + item.weightKg, 0);
  const rest = Math.max(0, total - accounted);
  const percent = (value: number) => (total > 0 ? (value / total) * 100 : 0);

  return (
    <div className={styles.gradeBar}>
      <div className={styles.gradeTrack} role="img" aria-label="分级称重占比">
        {GRADE_ORDER.map((code) => {
          const weight = weightOf.get(code) ?? 0;
          if (weight <= 0) return null;
          return (
            <span
              key={code}
              className={`${styles.gradeSeg} ${SEG_CLASS[code]}`}
              style={{ width: `${percent(weight)}%` }}
              title={`${HARVEST_GRADE_LABEL[code]} ${formatKg(weight)} kg`}
            />
          );
        })}
        {rest > 0.001 && (
          <span
            className={`${styles.gradeSeg} ${styles.gradeRest}`}
            style={{ width: `${percent(rest)}%` }}
            title={`差额/未分级 ${formatKg(rest)} kg`}
          />
        )}
      </div>
      <div className={styles.gradeLegend}>
        {GRADE_ORDER.map((code) => {
          const weight = weightOf.get(code) ?? 0;
          if (weight <= 0) return null;
          return (
            <span key={code} className={styles.gradeLegendItem}>
              <i className={`${styles.gradeDot} ${SEG_CLASS[code]}`} />
              {HARVEST_GRADE_LABEL[code]} <b>{formatKg(weight)}</b> kg
            </span>
          );
        })}
        {rest > 0.001 && (
          <span className={styles.gradeLegendItem}>
            <i className={`${styles.gradeDot} ${styles.gradeRest}`} />
            差额/未分级 <b>{formatKg(rest)}</b> kg
          </span>
        )}
      </div>
    </div>
  );
}
