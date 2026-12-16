import { Button } from "@arco-design/web-react";
import {
  Apple,
  Bug,
  CalendarRange,
  Camera,
  ClipboardCheck,
  Clock,
  Droplets,
  Image as ImageIcon,
  Package,
  Scissors,
  SprayCan,
  Sprout,
  UserRound,
} from "lucide-react";

import { StatusPill, type PillTone } from "@/components/ui";

import { BusinessCard } from "../components/BusinessCard";
import { PlotTag, VarietyTag } from "../components/OrchardTag";
import {
  PLAN_STATUS_LABEL,
  SCOUTING_SEVERITY_LABEL,
  TASK_STATUS_LABEL,
  TASK_TYPE_LABEL,
  type PlanStatus,
  type ScoutingRecordItem,
  type ScoutingSeverity,
  type TaskItem,
  type TaskStatus,
  type TaskType,
  type WorkPlanItem,
  type WorkRecordItem,
} from "../mock";
import styles from "./TasksPage.module.scss";

const PLAN_TONE: Record<PlanStatus, PillTone> = {
  planned: "neutral",
  doing: "primary",
  done: "success",
};

const TASK_TONE: Record<TaskStatus, PillTone> = {
  planned: "neutral",
  assigned: "warning",
  doing: "primary",
  done: "success",
  canceled: "danger",
};

const SEVERITY_TONE: Record<ScoutingSeverity, PillTone> = {
  low: "neutral",
  medium: "warning",
  high: "danger",
};

const SEVERITY_CARD: Record<ScoutingSeverity, string> = {
  low: styles.scoutingLow ?? "",
  medium: styles.scoutingMedium ?? "",
  high: styles.scoutingHigh ?? "",
};

const BOARD_STATUSES: TaskStatus[] = ["planned", "assigned", "doing", "done", "canceled"];

const TYPE_ICON: Record<TaskType, typeof Scissors> = {
  prune: Scissors,
  fertilize: Sprout,
  irrigate: Droplets,
  spray: SprayCan,
  bag: Package,
  harvest: Apple,
  patrol: ClipboardCheck,
};

/** 生产计划：卡片网格（季节签 + 地块木牌 + 品种叶标 + 起止时间）。 */
export function PlanGrid({ plans }: { plans: WorkPlanItem[] }) {
  return (
    <div className={styles.planGrid}>
      {plans.map((plan) => (
        <BusinessCard key={plan.id} variant="plain" className={styles.planCard}>
          <header className={styles.planHead}>
            <span className={styles.seasonTag}>{plan.season}</span>
            <StatusPill tone={PLAN_TONE[plan.status]}>{PLAN_STATUS_LABEL[plan.status]}</StatusPill>
          </header>
          <h4 className={styles.planTitle}>{plan.title}</h4>
          <div className={styles.tagRow}>
            <PlotTag>{plan.plot}</PlotTag>
            <VarietyTag>{plan.variety}</VarietyTag>
          </div>
          <div className={styles.planPeriod}>
            <CalendarRange size={13} />
            {plan.period}
          </div>
        </BusinessCard>
      ))}
      {plans.length === 0 && <div className={styles.emptyBlock}>还没有生产计划，先新建一条。</div>}
    </div>
  );
}

/** 农事任务：五列状态看板，卡片带农事类型图标、地块/品种标签与负责人。 */
export function TaskBoard({
  tasks,
  onAssign,
  onMove,
  onCancel,
}: {
  tasks: TaskItem[];
  onAssign: (task: TaskItem) => void;
  onMove: (task: TaskItem, status: TaskStatus) => void;
  onCancel: (task: TaskItem) => void;
}) {
  return (
    <div className={styles.board}>
      {BOARD_STATUSES.map((status) => {
        const columnTasks = tasks.filter((task) => task.status === status);
        return (
          <section key={status} className={styles.boardCol}>
            <header className={styles.boardHead}>
              <span>{TASK_STATUS_LABEL[status]}</span>
              <StatusPill tone={TASK_TONE[status]}>{columnTasks.length}</StatusPill>
            </header>
            <div className={styles.cardList}>
              {columnTasks.map((task) => {
                const TypeIcon = TYPE_ICON[task.type];
                return (
                  <BusinessCard variant="plain" className={styles.taskCard} key={task.id}>
                    <div className={styles.taskCardHead}>
                      <span className={styles.taskTypeIcon}>
                        <TypeIcon size={15} />
                      </span>
                      <span className={styles.typeLabel}>{TASK_TYPE_LABEL[task.type]}</span>
                    </div>
                    <b className={styles.taskTitle}>{task.title}</b>
                    <div className={styles.tagRow}>
                      <PlotTag>{task.plot}</PlotTag>
                      <VarietyTag>{task.variety}</VarietyTag>
                    </div>
                    <div className={styles.taskMetaRow}>
                      <span>
                        <UserRound size={12} />
                        {task.assignee || "未指派"}
                      </span>
                      <span>
                        <Clock size={12} />
                        {task.planTime}
                      </span>
                    </div>
                    {status !== "done" && status !== "canceled" && (
                      <div className={styles.taskActions}>
                        {status === "planned" && (
                          <Button size="mini" type="primary" onClick={() => onAssign(task)}>
                            派工
                          </Button>
                        )}
                        {status === "assigned" && (
                          <>
                            <Button size="mini" onClick={() => onAssign(task)}>改派</Button>
                            <Button size="mini" type="primary" onClick={() => onMove(task, "doing")}>
                              开始
                            </Button>
                          </>
                        )}
                        {status === "doing" && (
                          <>
                            <Button size="mini" onClick={() => onAssign(task)}>改派</Button>
                            <Button size="mini" type="primary" onClick={() => onMove(task, "done")}>
                              完成
                            </Button>
                          </>
                        )}
                        <Button size="mini" status="danger" onClick={() => onCancel(task)}>
                          取消
                        </Button>
                      </div>
                    )}
                  </BusinessCard>
                );
              })}
              {columnTasks.length === 0 && (
                <div className={styles.emptyCol}>暂无{TASK_STATUS_LABEL[status]}任务</div>
              )}
            </div>
          </section>
        );
      })}
    </div>
  );
}

/** 执行记录：时间轴卡片（日期块 + 类型图标 + 用料 chips + 照片数）。 */
export function RecordTimeline({ records }: { records: WorkRecordItem[] }) {
  return (
    <div className={styles.timeline}>
      {records.map((record) => {
        const TypeIcon = TYPE_ICON[record.type];
        const [date, time = ""] = record.executedAt.split(" ");
        return (
          <article key={record.id} className={styles.recordItem}>
            <div className={styles.recordDate}>
              <b>{date}</b>
              <small>{time}</small>
            </div>
            <BusinessCard as="div" variant="paper" hover={false} className={styles.recordCard}>
              <header className={styles.recordHead}>
                <span className={styles.recordIcon}>
                  <TypeIcon size={15} />
                </span>
                <div className={styles.recordTitleWrap}>
                  <b>{record.taskTitle}</b>
                  <small>
                    {record.operator} · {record.hours.toFixed(1)} h
                  </small>
                </div>
                {record.supplemental && <span className={styles.stampTag}>补录</span>}
              </header>
              <div className={styles.tagRow}>
                <PlotTag>{record.plot}</PlotTag>
                <VarietyTag>{record.variety}</VarietyTag>
                {record.materials.map((material) => (
                  <span key={material.name} className={styles.materialChip}>
                    {material.name} {material.qty}
                    {material.unit}
                  </span>
                ))}
              </div>
              {record.note && <p className={styles.recordNote}>{record.note}</p>}
              <footer className={styles.recordFoot}>
                <Camera size={13} />
                {record.photos > 0 ? `${record.photos} 张照片` : "无照片"}
              </footer>
            </BusinessCard>
          </article>
        );
      })}
    </div>
  );
}

/** 巡园记录：卡片网格（严重度描边 + 拟物照片格）。 */
export function ScoutingGrid({ scoutings }: { scoutings: ScoutingRecordItem[] }) {
  return (
    <div className={styles.scoutingGrid}>
      {scoutings.map((item) => (
        <BusinessCard key={item.id} variant="paper" hover={false} className={`${styles.scoutingCard} ${SEVERITY_CARD[item.severity]}`}>
          <header className={styles.scoutingHead}>
            <span className={styles.scoutingIcon}>
              <Bug size={15} />
            </span>
            <div className={styles.scoutingTitleWrap}>
              <b>{item.issueType}</b>
              <small>{item.foundAt}</small>
            </div>
            <StatusPill tone={SEVERITY_TONE[item.severity]}>
              {SCOUTING_SEVERITY_LABEL[item.severity]}
            </StatusPill>
          </header>
          <div className={styles.tagRow}>
            <PlotTag>{item.plot}</PlotTag>
            <VarietyTag>{item.variety}</VarietyTag>
          </div>
          {item.note && <p className={styles.scoutingNote}>{item.note}</p>}
          <div className={styles.photoStrip}>
            {Array.from({ length: Math.min(item.photos, 3) }).map((_, index) => (
              <span key={index} className={styles.photoTile}>
                <ImageIcon size={14} />
              </span>
            ))}
            {item.photos === 0 && <span className={styles.noPhoto}>无现场照片</span>}
            {item.photos > 3 && <span className={styles.morePhoto}>+{item.photos - 3}</span>}
          </div>
        </BusinessCard>
      ))}
    </div>
  );
}
