import { Button } from "@arco-design/web-react";
import dayjs from "dayjs";
import {
  Apple,
  Bug,
  CalendarRange,
  ClipboardCheck,
  Clock,
  Droplets,
  Package,
  Scissors,
  SprayCan,
  Sprout,
  UserRound,
} from "lucide-react";

import { StatusPill, type PillTone } from "@/components/ui";

import { BusinessCard } from "../components/BusinessCard";
import { PlotTag } from "../components/OrchardTag";
import {
  SCOUTING_SEVERITY_LABEL,
  TASK_STATUS_LABEL,
  TASK_TYPE_LABEL,
  type ScoutingItem,
  type ScoutingSeverity,
  type TaskStatus,
  type TaskType,
  type WorkPlanItem,
  type WorkRecordItem,
  type WorkRecordKind,
  type WorkTaskItem,
} from "./types";
import styles from "./TasksPage.module.scss";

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
  other: ClipboardCheck,
};

const KIND_ICON: Record<WorkRecordKind, typeof SprayCan> = {
  pesticide: SprayCan,
  fertilizer: Sprout,
};

const KIND_TONE: Record<WorkRecordKind, PillTone> = {
  pesticide: "danger",
  fertilizer: "success",
};

const periodText = (startAt: string, endAt: string): string =>
  `${dayjs(startAt).format("MM-DD")} ~ ${dayjs(endAt).format("MM-DD")}`;

const timeText = (value: string): string => dayjs(value).format("MM-DD HH:mm");

/** 生产计划：卡片网格（季节签 + 地块木牌 + 起止时间 + 备注）。 */
export function PlanGrid({
  plans,
  plotName,
}: {
  plans: WorkPlanItem[];
  plotName: (plotId: string) => string;
}) {
  return (
    <div className={styles.planGrid}>
      {plans.map((plan) => (
        <BusinessCard key={plan.id} variant="plain" className={styles.planCard}>
          <header className={styles.planHead}>
            <span className={styles.seasonTag}>{plan.season}</span>
          </header>
          <h4 className={styles.planTitle}>{plan.title}</h4>
          <div className={styles.tagRow}>
            <PlotTag>{plotName(plan.plot_id)}</PlotTag>
          </div>
          <div className={styles.planPeriod}>
            <CalendarRange size={13} />
            {periodText(plan.start_at, plan.end_at)}
          </div>
          {plan.remark && <p className={styles.recordNote}>{plan.remark}</p>}
        </BusinessCard>
      ))}
      {plans.length === 0 && <div className={styles.emptyBlock}>还没有生产计划，先新建一条。</div>}
    </div>
  );
}

/** 农事任务：五列状态看板，卡片带农事类型图标、地块标签与负责人。 */
export function TaskBoard({
  tasks,
  plotName,
  employeeName,
  onAssign,
  onMove,
  onCancel,
}: {
  tasks: WorkTaskItem[];
  plotName: (plotId: string) => string;
  employeeName: (employeeId: string) => string;
  onAssign: (task: WorkTaskItem) => void;
  onMove: (task: WorkTaskItem, status: TaskStatus) => void;
  onCancel: (task: WorkTaskItem) => void;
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
                const TypeIcon = TYPE_ICON[task.type] ?? ClipboardCheck;
                return (
                  <BusinessCard variant="plain" className={styles.taskCard} key={task.id}>
                    <div className={styles.taskCardHead}>
                      <span className={styles.taskTypeIcon}>
                        <TypeIcon size={15} />
                      </span>
                      <span className={styles.typeLabel}>{TASK_TYPE_LABEL[task.type] ?? task.type}</span>
                    </div>
                    <b className={styles.taskTitle}>{task.title}</b>
                    <div className={styles.tagRow}>
                      <PlotTag>{plotName(task.plot_id)}</PlotTag>
                    </div>
                    <div className={styles.taskMetaRow}>
                      <span>
                        <UserRound size={12} />
                        {task.assignee_id ? employeeName(task.assignee_id) : "未指派"}
                      </span>
                      <span>
                        <Clock size={12} />
                        {timeText(task.planned_at)}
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

/** 用药/施肥记录：时间轴卡片（日期块 + 类型签 + 用量 chip + 备注）。 */
export function WorkRecordList({
  records,
  plotName,
}: {
  records: WorkRecordItem[];
  plotName: (plotId: string) => string;
}) {
  return (
    <div className={styles.timeline}>
      {records.map((record) => {
        const KindIcon = KIND_ICON[record.kind] ?? SprayCan;
        const [date, time = ""] = timeText(record.operated_at).split(" ");
        return (
          <article key={record.id} className={styles.recordItem}>
            <div className={styles.recordDate}>
              <b>{date}</b>
              <small>{time}</small>
            </div>
            <BusinessCard as="div" variant="paper" hover={false} className={styles.recordCard}>
              <header className={styles.recordHead}>
                <span className={styles.recordIcon}>
                  <KindIcon size={15} />
                </span>
                <div className={styles.recordTitleWrap}>
                  <b>{record.material_name}</b>
                  <small>{plotName(record.plot_id)}</small>
                </div>
                <StatusPill tone={KIND_TONE[record.kind] ?? "neutral"}>
                  {record.kind === "pesticide" ? "用药" : "施肥"}
                </StatusPill>
              </header>
              <div className={styles.tagRow}>
                <PlotTag>{plotName(record.plot_id)}</PlotTag>
                <span className={styles.materialChip}>
                  {record.quantity} {record.unit}
                </span>
              </div>
              {record.note && <p className={styles.recordNote}>{record.note}</p>}
            </BusinessCard>
          </article>
        );
      })}
      {records.length === 0 && <div className={styles.emptyBlock}>还没有用药/施肥记录。</div>}
    </div>
  );
}

/** 巡园记录：卡片网格（严重度描边 + 地块与时间）。 */
export function ScoutingGrid({
  scoutings,
  plotName,
}: {
  scoutings: ScoutingItem[];
  plotName: (plotId: string) => string;
}) {
  return (
    <div className={styles.scoutingGrid}>
      {scoutings.map((item) => (
        <BusinessCard
          key={item.id}
          variant="paper"
          hover={false}
          className={`${styles.scoutingCard} ${SEVERITY_CARD[item.severity] ?? ""}`}
        >
          <header className={styles.scoutingHead}>
            <span className={styles.scoutingIcon}>
              <Bug size={15} />
            </span>
            <div className={styles.scoutingTitleWrap}>
              <b>{item.issue_type}</b>
              <small>{timeText(item.found_at)}</small>
            </div>
            <StatusPill tone={SEVERITY_TONE[item.severity] ?? "neutral"}>
              {SCOUTING_SEVERITY_LABEL[item.severity] ?? item.severity}
            </StatusPill>
          </header>
          <div className={styles.tagRow}>
            <PlotTag>{plotName(item.plot_id)}</PlotTag>
          </div>
          {item.note && <p className={styles.scoutingNote}>{item.note}</p>}
        </BusinessCard>
      ))}
      {scoutings.length === 0 && <div className={styles.emptyBlock}>还没有巡园记录。</div>}
    </div>
  );
}
