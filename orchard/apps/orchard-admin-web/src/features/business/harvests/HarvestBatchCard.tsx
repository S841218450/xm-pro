import { Button } from "@arco-design/web-react";
import { CalendarDays, FlaskConical, Scale } from "lucide-react";

import { StatusPill } from "@/components/ui";

import { BusinessCard } from "../components/BusinessCard";
import { GradeBar } from "../components/GradeBar";
import { PlotTag, VarietyTag } from "../components/OrchardTag";
import { HARVEST_GRADE_LABEL, HARVEST_STATUS_LABEL, type HarvestBatchItem } from "../mock";
import { formatKg, gradeWeight } from "../utils";
import styles from "./HarvestsPage.module.scss";

/** 采收批次卡：批次纸签 + 地块木牌/品种叶标 + 大重量 + 分级占比条 + 质检条。 */
export function HarvestBatchCard({
  batch,
  onQuality,
}: {
  batch: HarvestBatchItem;
  onQuality: (batch: HarvestBatchItem) => void;
}) {
  return (
    <BusinessCard variant="paper" className={styles.batchCard}>
      <header className={styles.batchHead}>
        <span className={styles.batchTag}>
          <i className={styles.batchTagHole} aria-hidden />
          {batch.batchNo}
        </span>
        <StatusPill tone={batch.status === "recorded" ? "success" : "neutral"}>
          {HARVEST_STATUS_LABEL[batch.status]}
        </StatusPill>
      </header>

      <div className={styles.batchTop}>
        <div className={styles.tagRow}>
          <PlotTag>{batch.plot}</PlotTag>
          <VarietyTag>{batch.variety}</VarietyTag>
        </div>
        <span className={styles.batchDate}>
          <CalendarDays size={13} />
          {batch.date}
        </span>
      </div>

      <div className={styles.batchWeightRow}>
        <div className={styles.batchWeight}>
          <span className={styles.batchWeightIcon}>
            <Scale size={17} />
          </span>
          <b>{formatKg(batch.totalWeightKg)}</b>
          <small>kg</small>
        </div>
        {batch.quality?.sugarContent !== undefined && (
          <span className={styles.sugarChip}>
            <FlaskConical size={12} />
            糖度 {batch.quality.sugarContent}°Bx
          </span>
        )}
      </div>

      <div className={styles.batchGradeBox}>
        <span className={styles.sectionLabel}>
          分级称重 ·
          {HARVEST_GRADE_LABEL.special} {formatKg(gradeWeight(batch, "special"))} /{" "}
          {HARVEST_GRADE_LABEL.first} {formatKg(gradeWeight(batch, "first"))}
        </span>
        <GradeBar grades={batch.grades} totalWeightKg={batch.totalWeightKg} />
      </div>

      {batch.quality && (
        <div className={styles.qualityLine}>
          <span>外观：{batch.quality.appearance || "未记录"}</span>
          {batch.quality.reportUrl && <span className={styles.reportTag}>检测报告</span>}
        </div>
      )}
      {batch.remark && <p className={styles.batchRemark}>{batch.remark}</p>}

      <footer className={styles.batchFoot}>
        <span className={styles.batchFootHint}>
          {batch.quality ? "质检已登记" : "质检未登记（选填）"}
        </span>
        <Button
          size="mini"
          shape="round"
          type={batch.quality ? "secondary" : "primary"}
          icon={<FlaskConical size={13} />}
          onClick={() => onQuality(batch)}
        >
          {batch.quality ? "修改质检" : "登记质检"}
        </Button>
      </footer>
    </BusinessCard>
  );
}
