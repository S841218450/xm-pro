import { Button, Form, Tabs } from "@arco-design/web-react";
import dayjs from "dayjs";
import { Bug, CalendarRange, ClipboardList, NotebookPen, Plus } from "lucide-react";
import { useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";
import { MetricCard, MetricGrid, PanelCard } from "@/components/ui";

import {
  PLOT_SELECT_OPTIONS,
  TASK_STATUS_LABEL,
  TEAM_SELECT_OPTIONS,
  VARIETY_SELECT_OPTIONS,
  scoutingRecords,
  taskList,
  teamOptions,
  workPlans,
  workRecords,
  type ScoutingRecordItem,
  type TaskItem,
  type TaskStatus,
  type WorkPlanItem,
  type WorkRecordItem,
} from "../mock";
import { TasksOverlays } from "./TasksOverlays";
import type {
  AssignFormValues,
  PlanFormValues,
  RecordFormValues,
  ScoutingFormValues,
  TaskFormValues,
} from "./TasksOverlays";
import { PlanGrid, RecordTimeline, ScoutingGrid, TaskBoard } from "./TaskViews";
import styles from "./TasksPage.module.scss";

const NOW_TEXT = () => dayjs().format("YYYY-MM-DD HH:mm");

/** 生产经营 · 生产计划 / 农事任务 / 执行记录 / 巡园记录（mock）。 */
export function TasksPage() {
  const { message, modal } = useArcoFeedback();

  const [plans, setPlans] = useState<WorkPlanItem[]>(workPlans);
  const [tasks, setTasks] = useState<TaskItem[]>(taskList);
  const [records, setRecords] = useState<WorkRecordItem[]>(workRecords);
  const [scoutings, setScoutings] = useState<ScoutingRecordItem[]>(scoutingRecords);

  const [planDrawerOpen, setPlanDrawerOpen] = useState(false);
  const [taskDrawerOpen, setTaskDrawerOpen] = useState(false);
  const [recordDrawerOpen, setRecordDrawerOpen] = useState(false);
  const [scoutingDrawerOpen, setScoutingDrawerOpen] = useState(false);
  const [assigning, setAssigning] = useState<TaskItem | null>(null);

  const [planForm] = Form.useForm<PlanFormValues>();
  const [taskForm] = Form.useForm<TaskFormValues>();
  const [assignForm] = Form.useForm<AssignFormValues>();
  const [recordForm] = Form.useForm<RecordFormValues>();
  const [scoutingForm] = Form.useForm<ScoutingFormValues>();

  /* ---------- 生产计划 ---------- */

  function openPlanCreate() {
    planForm.resetFields();
    planForm.setFieldsValue({
      season: "2026 冬",
      plot: PLOT_SELECT_OPTIONS[0]?.value,
      variety: VARIETY_SELECT_OPTIONS[0]?.value,
      period: "12-20 ~ 12-31",
    });
    setPlanDrawerOpen(true);
  }

  async function submitPlan() {
    let values: PlanFormValues;
    try {
      values = await planForm.validate();
    } catch {
      return;
    }
    const plan: WorkPlanItem = {
      id: `wp-${Date.now()}`,
      title: values.title.trim(),
      season: values.season.trim(),
      plot: values.plot,
      variety: values.variety,
      period: values.period.trim(),
      status: "planned",
    };
    setPlans((list) => [...list, plan]);
    setPlanDrawerOpen(false);
    message.success?.("生产计划已保存（mock）");
  }

  /* ---------- 农事任务 ---------- */

  function openTaskCreate() {
    taskForm.resetFields();
    taskForm.setFieldsValue({
      type: "prune",
      plot: PLOT_SELECT_OPTIONS[0]?.value,
      variety: VARIETY_SELECT_OPTIONS[0]?.value,
      planTime: NOW_TEXT(),
    });
    setTaskDrawerOpen(true);
  }

  async function submitTask() {
    let values: TaskFormValues;
    try {
      values = await taskForm.validate();
    } catch {
      return;
    }
    const task: TaskItem = {
      id: `t-${Date.now()}`,
      title: values.title.trim(),
      type: values.type,
      plot: values.plot,
      variety: values.variety,
      assignee: values.assignee ?? "",
      planTime: values.planTime,
      status: values.assignee ? "assigned" : "planned",
    };
    setTasks((list) => [...list, task]);
    setTaskDrawerOpen(false);
    message.success?.("农事任务已创建（mock）");
  }

  function openAssign(task: TaskItem) {
    assignForm.resetFields();
    assignForm.setFieldsValue({
      assignee: task.assignee || TEAM_SELECT_OPTIONS[0]?.value || "",
    });
    setAssigning(task);
  }

  async function submitAssign() {
    if (!assigning) return;
    let values: AssignFormValues;
    try {
      values = await assignForm.validate();
    } catch {
      return;
    }
    const target = assigning;
    setTasks((list) =>
      list.map((task) =>
        task.id === target.id
          ? {
              ...task,
              assignee: values.assignee,
              status: task.status === "planned" ? "assigned" : task.status,
            }
          : task,
      ),
    );
    setAssigning(null);
    message.success?.(
      `「${target.title}」已${target.status === "planned" ? "派工" : "改派"}给 ${values.assignee}（mock）`,
    );
  }

  function moveTask(task: TaskItem, status: TaskStatus) {
    setTasks((list) =>
      list.map((item) => (item.id === task.id ? { ...item, status } : item)),
    );
    message.success?.(`「${task.title}」已更新为${TASK_STATUS_LABEL[status]}（mock）`);
  }

  function cancelTask(task: TaskItem) {
    modal.confirm?.({
      title: "取消任务",
      content: `确认取消「${task.title}」？取消后保留记录，不会从数据中删除。`,
      okText: "确认取消",
      okButtonProps: { status: "danger" },
      onOk: () => moveTask(task, "canceled"),
    });
  }

  /* ---------- 执行记录 ---------- */

  function openRecordCreate() {
    recordForm.resetFields();
    const firstTask = tasks.find((task) => task.status !== "canceled") ?? tasks[0];
    recordForm.setFieldsValue({
      taskTitle: firstTask?.title,
      executedAt: NOW_TEXT(),
      hours: 1,
      operator: teamOptions[0],
      photos: 0,
      materialUnit: "kg",
    });
    setRecordDrawerOpen(true);
  }

  async function submitRecord() {
    let values: RecordFormValues;
    try {
      values = await recordForm.validate();
    } catch {
      return;
    }
    const task = tasks.find((item) => item.title === values.taskTitle);
    const materials =
      values.materialName && values.materialQty
        ? [
            {
              name: values.materialName.trim(),
              qty: values.materialQty,
              unit: values.materialUnit?.trim() || "kg",
            },
          ]
        : [];
    const record: WorkRecordItem = {
      id: `wr-${Date.now()}`,
      taskTitle: values.taskTitle,
      type: task?.type ?? "patrol",
      plot: task?.plot ?? PLOT_SELECT_OPTIONS[0]?.value ?? "",
      variety: task?.variety ?? VARIETY_SELECT_OPTIONS[0]?.value ?? "",
      executedAt: values.executedAt,
      hours: values.hours,
      operator: values.operator.trim(),
      materials,
      photos: values.photos,
      note: values.note?.trim() || undefined,
      supplemental: true,
    };
    setRecords((list) => [record, ...list]);
    setRecordDrawerOpen(false);
    message.success?.("执行记录已补录（mock，不覆盖原记录）");
  }

  /* ---------- 巡园记录 ---------- */

  function openScoutingCreate() {
    scoutingForm.resetFields();
    scoutingForm.setFieldsValue({
      plot: PLOT_SELECT_OPTIONS[0]?.value,
      variety: VARIETY_SELECT_OPTIONS[0]?.value,
      foundAt: NOW_TEXT(),
      severity: "low",
      photos: 0,
    });
    setScoutingDrawerOpen(true);
  }

  async function submitScouting() {
    let values: ScoutingFormValues;
    try {
      values = await scoutingForm.validate();
    } catch {
      return;
    }
    const item: ScoutingRecordItem = {
      id: `sr-${Date.now()}`,
      plot: values.plot,
      variety: values.variety,
      foundAt: values.foundAt,
      issueType: values.issueType.trim(),
      severity: values.severity,
      photos: values.photos,
      note: values.note?.trim() || undefined,
    };
    setScoutings((list) => [item, ...list]);
    setScoutingDrawerOpen(false);
    message.success?.("巡园记录已保存（mock）");
  }

  const activeTasks = tasks.filter(
    (task) => task.status === "planned" || task.status === "assigned" || task.status === "doing",
  );
  const attentionScoutings = scoutings.filter((item) => item.severity !== "low");

  return (
    <div className={styles.page}>
      <MetricGrid>
        <MetricCard
          icon={<CalendarRange size={20} />}
          label="生产计划"
          value={plans.length}
          unit="个"
          sub={`执行中 ${plans.filter((plan) => plan.status === "doing").length} · 待开始 ${plans.filter((plan) => plan.status === "planned").length}`}
          tone="green"
        />
        <MetricCard
          icon={<ClipboardList size={20} />}
          label="待推进任务"
          value={activeTasks.length}
          unit="条"
          sub={`待开始 ${tasks.filter((t) => t.status === "planned").length} · 已派工 ${tasks.filter((t) => t.status === "assigned").length} · 执行中 ${tasks.filter((t) => t.status === "doing").length}`}
          tone="amber"
        />
        <MetricCard
          icon={<NotebookPen size={20} />}
          label="执行记录"
          value={records.length}
          unit="条"
          sub={`其中补录 ${records.filter((record) => record.supplemental).length} 条`}
          tone="neutral"
        />
        <MetricCard
          icon={<Bug size={20} />}
          label="巡园关注"
          value={attentionScoutings.length}
          unit="条"
          sub={`共 ${scoutings.length} 条巡园记录`}
          tone="red"
        />
      </MetricGrid>

      <PanelCard flush>
        <Tabs defaultActiveTab="tasks">
          <Tabs.TabPane
            key="plans"
            title={
              <span className={styles.tabTitle}>
                <CalendarRange size={14} />
                生产计划
              </span>
            }
          >
            <div className={styles.tabBody}>
              <div className={styles.tabToolbar}>
                <span className={styles.hint}>
                  按地块 + 品种制定季度计划，地块是最小管理单位。
                </span>
                <Button type="primary" size="small" icon={<Plus size={13} />} onClick={openPlanCreate}>
                  新建计划
                </Button>
              </div>
              <PlanGrid plans={plans} />
            </div>
          </Tabs.TabPane>

          <Tabs.TabPane
            key="tasks"
            title={
              <span className={styles.tabTitle}>
                <ClipboardList size={14} />
                农事任务
              </span>
            }
          >
            <div className={styles.tabBody}>
              <div className={styles.tabToolbar}>
                <span className={styles.hint}>
                  待开始 → 已派工 → 执行中 → 已完成 / 已取消；负责人变更留痕。
                </span>
                <Button type="primary" size="small" icon={<Plus size={13} />} onClick={openTaskCreate}>
                  新建任务
                </Button>
              </div>
              <TaskBoard tasks={tasks} onAssign={openAssign} onMove={moveTask} onCancel={cancelTask} />
            </div>
          </Tabs.TabPane>

          <Tabs.TabPane
            key="records"
            title={
              <span className={styles.tabTitle}>
                <NotebookPen size={14} />
                执行记录
              </span>
            }
          >
            <div className={styles.tabBody}>
              <div className={styles.tabToolbar}>
                <span className={styles.hint}>
                  补录不覆盖原值（追加一条并标记「补录」）；用药只记名称与用量，不做剂量建议。
                </span>
                <Button type="primary" size="small" icon={<Plus size={13} />} onClick={openRecordCreate}>
                  补录记录
                </Button>
              </div>
              <RecordTimeline records={records} />
            </div>
          </Tabs.TabPane>

          <Tabs.TabPane
            key="scouting"
            title={
              <span className={styles.tabTitle}>
                <Bug size={14} />
                巡园记录
              </span>
            }
          >
            <div className={styles.tabBody}>
              <div className={styles.tabToolbar}>
                <span className={styles.hint}>
                  巡园 / 病虫害记录按地块与品种登记，不建单树档案。
                </span>
                <Button type="primary" size="small" icon={<Plus size={13} />} onClick={openScoutingCreate}>
                  新增记录
                </Button>
              </div>
              <ScoutingGrid scoutings={scoutings} />
            </div>
          </Tabs.TabPane>
        </Tabs>
      </PanelCard>

      <TasksOverlays
        planOpen={planDrawerOpen}
        onClosePlan={() => setPlanDrawerOpen(false)}
        planForm={planForm}
        onSubmitPlan={() => void submitPlan()}
        taskOpen={taskDrawerOpen}
        onCloseTask={() => setTaskDrawerOpen(false)}
        taskForm={taskForm}
        onSubmitTask={() => void submitTask()}
        assigning={assigning}
        onCloseAssign={() => setAssigning(null)}
        assignForm={assignForm}
        onSubmitAssign={() => void submitAssign()}
        recordOpen={recordDrawerOpen}
        onCloseRecord={() => setRecordDrawerOpen(false)}
        recordForm={recordForm}
        onSubmitRecord={() => void submitRecord()}
        scoutingOpen={scoutingDrawerOpen}
        onCloseScouting={() => setScoutingDrawerOpen(false)}
        scoutingForm={scoutingForm}
        onSubmitScouting={() => void submitScouting()}
        tasks={tasks}
      />
    </div>
  );
}
