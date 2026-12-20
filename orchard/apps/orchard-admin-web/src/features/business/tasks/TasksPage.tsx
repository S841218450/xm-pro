/* # guard: allow-FE-004 历史存量页面，待后续批次拆分 */
import { Button, Form, Tabs } from "@arco-design/web-react";
import dayjs from "dayjs";
import { Bug, CalendarRange, NotebookPen, ClipboardList, Plus } from "lucide-react";
import { useState } from "react";
import { useRequest } from "ahooks";

import { useArcoFeedback } from "@/components/arco-feedback";
import { MetricCard, MetricGrid, PanelCard } from "@/components/ui";

import { listEmployees, listPlots } from "../../masterdata/services";
import {
  createPlan,
  createScouting,
  createTask,
  createWorkRecord,
  listPlans,
  listScoutings,
  listTasks,
  listWorkRecords,
  updateTask,
} from "./services";
import { PlanGrid, ScoutingGrid, TaskBoard, WorkRecordList } from "./TaskViews";
import { TASK_STATUS_LABEL, type TaskStatus, type WorkTaskItem } from "./types";
import { TasksOverlays } from "./TasksOverlays";
import type {
  AssignFormValues,
  PlanFormValues,
  RecordFormValues,
  ScoutingFormValues,
  TaskFormValues,
} from "./TasksOverlays";
import styles from "./TasksPage.module.scss";

/** 看板/卡片视图一次取整页（分页上限 100），本地验证期数据量内够用。 */
const PAGE_SIZE = 100;

const NOW = () => dayjs();

/** 生产经营 · 生产计划 / 农事任务 / 用药施肥 / 巡园记录（真实接口 /admin/production/*）。 */
export function TasksPage() {
  const { message, modal } = useArcoFeedback();

  /* ---------- 引用数据：地块与员工下拉 ---------- */

  const { data: plotData } = useRequest(() => listPlots({ page: 1, page_size: PAGE_SIZE }));
  const { data: employeeData } = useRequest(() =>
    listEmployees({ page: 1, page_size: PAGE_SIZE }),
  );
  const plots = plotData?.list ?? [];
  // 操作人/负责人 = 在职员工（家人名单选择器口径，H5-0）
  const employees = (employeeData?.list ?? []).filter((item) => item.status === "active");
  const plotName = (plotId: string) => plots.find((plot) => plot.id === plotId)?.name ?? plotId;
  const employeeName = (employeeId: string) =>
    employees.find((item) => item.id === employeeId)?.name ?? "已离职员工";

  /* ---------- 四类列表 ---------- */

  const { data: planData, refresh: refreshPlans } = useRequest(() =>
    listPlans({ page: 1, page_size: PAGE_SIZE }),
  );
  const { data: taskData, refresh: refreshTasks } = useRequest(() =>
    listTasks({ page: 1, page_size: PAGE_SIZE }),
  );
  const { data: recordData, refresh: refreshRecords } = useRequest(() =>
    listWorkRecords({ page: 1, page_size: PAGE_SIZE }),
  );
  const { data: scoutingData, refresh: refreshScoutings } = useRequest(() =>
    listScoutings({ page: 1, page_size: PAGE_SIZE }),
  );

  const plans = planData?.list ?? [];
  const tasks = taskData?.list ?? [];
  const records = recordData?.list ?? [];
  const scoutings = scoutingData?.list ?? [];

  const [planDrawerOpen, setPlanDrawerOpen] = useState(false);
  const [taskDrawerOpen, setTaskDrawerOpen] = useState(false);
  const [recordDrawerOpen, setRecordDrawerOpen] = useState(false);
  const [scoutingDrawerOpen, setScoutingDrawerOpen] = useState(false);
  const [assigning, setAssigning] = useState<WorkTaskItem | null>(null);

  const [planForm] = Form.useForm<PlanFormValues>();
  const [taskForm] = Form.useForm<TaskFormValues>();
  const [assignForm] = Form.useForm<AssignFormValues>();
  const [recordForm] = Form.useForm<RecordFormValues>();
  const [scoutingForm] = Form.useForm<ScoutingFormValues>();

  /* ---------- 生产计划 ---------- */

  function openPlanCreate() {
    planForm.resetFields();
    planForm.setFieldsValue({
      season: `${NOW().year()} 冬`,
      plot_id: plots[0]?.id,
      start_at: NOW(),
      end_at: NOW().add(11, "day"),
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
    try {
      await createPlan({
        plot_id: values.plot_id,
        season: values.season.trim(),
        title: values.title.trim(),
        start_at: values.start_at.format(),
        end_at: values.end_at.format(),
        remark: values.remark?.trim() || undefined,
      });
      setPlanDrawerOpen(false);
      message.success?.("生产计划已创建");
      refreshPlans();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "保存失败");
    }
  }

  /* ---------- 农事任务 ---------- */

  function openTaskCreate() {
    taskForm.resetFields();
    taskForm.setFieldsValue({
      type: "prune",
      plot_id: plots[0]?.id,
      planned_at: NOW(),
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
    try {
      await createTask({
        plot_id: values.plot_id,
        type: values.type,
        title: values.title.trim(),
        planned_at: values.planned_at.format(),
        assignee_id: values.assignee_id || undefined,
        status: values.assignee_id ? "assigned" : "planned",
      });
      setTaskDrawerOpen(false);
      message.success?.("农事任务已创建");
      refreshTasks();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "保存失败");
    }
  }

  function openAssign(task: WorkTaskItem) {
    assignForm.resetFields();
    assignForm.setFieldsValue({ assignee_id: task.assignee_id ?? employees[0]?.id });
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
    try {
      await updateTask(target.id, {
        assignee_id: values.assignee_id,
        ...(target.status === "planned" ? { status: "assigned" } : {}),
      });
      setAssigning(null);
      message.success?.(
        `「${target.title}」已${target.status === "planned" ? "派工" : "改派"}给 ${employeeName(values.assignee_id)}`,
      );
      refreshTasks();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "保存失败");
    }
  }

  async function moveTask(task: WorkTaskItem, status: TaskStatus) {
    try {
      await updateTask(task.id, { status });
      message.success?.(`「${task.title}」已更新为${TASK_STATUS_LABEL[status]}`);
      refreshTasks();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "更新失败");
    }
  }

  function cancelTask(task: WorkTaskItem) {
    modal.confirm?.({
      title: "取消任务",
      content: `确认取消「${task.title}」？取消后保留记录，不会从数据中删除。`,
      okText: "确认取消",
      okButtonProps: { status: "danger" },
      onOk: () => moveTask(task, "canceled"),
    });
  }

  /* ---------- 用药/施肥记录 ---------- */

  function openRecordCreate() {
    recordForm.resetFields();
    recordForm.setFieldsValue({
      kind: "pesticide",
      plot_id: plots[0]?.id,
      quantity: 1,
      unit: "kg",
      operated_at: NOW(),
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
    try {
      await createWorkRecord({
        plot_id: values.plot_id,
        kind: values.kind,
        material_name: values.material_name.trim(),
        quantity: values.quantity,
        unit: values.unit.trim(),
        operator_employee_id: values.operator_employee_id || undefined,
        operated_at: values.operated_at.format(),
        note: values.note?.trim() || undefined,
      });
      setRecordDrawerOpen(false);
      message.success?.("用药/施肥记录已保存");
      refreshRecords();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "保存失败");
    }
  }

  /* ---------- 巡园记录 ---------- */

  function openScoutingCreate() {
    scoutingForm.resetFields();
    scoutingForm.setFieldsValue({
      plot_id: plots[0]?.id,
      found_at: NOW(),
      severity: "low",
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
    try {
      await createScouting({
        plot_id: values.plot_id,
        found_at: values.found_at.format(),
        issue_type: values.issue_type.trim(),
        severity: values.severity,
        note: values.note?.trim() || undefined,
      });
      setScoutingDrawerOpen(false);
      message.success?.("巡园记录已保存");
      refreshScoutings();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "保存失败");
    }
  }

  const activeTasks = tasks.filter(
    (task) => task.status === "planned" || task.status === "assigned" || task.status === "doing",
  );
  const attentionScoutings = scoutings.filter((item) => item.severity !== "low");
  const pesticideCount = records.filter((record) => record.kind === "pesticide").length;
  const fertilizerCount = records.length - pesticideCount;

  return (
    <div className={styles.page}>
      <MetricGrid>
        <MetricCard
          icon={<CalendarRange size={20} />}
          label="生产计划"
          value={planData?.total ?? 0}
          unit="个"
          sub={`覆盖地块 ${new Set(plans.map((plan) => plan.plot_id)).size} 个`}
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
          label="用药/施肥记录"
          value={recordData?.total ?? 0}
          unit="条"
          sub={`用药 ${pesticideCount} · 施肥 ${fertilizerCount}`}
          tone="neutral"
        />
        <MetricCard
          icon={<Bug size={20} />}
          label="巡园关注"
          value={attentionScoutings.length}
          unit="条"
          sub={`共 ${scoutingData?.total ?? 0} 条巡园记录`}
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
                  按地块 + 季度制定计划，起止为计划执行期；地块是最小管理单位。
                </span>
                <Button type="primary" size="small" icon={<Plus size={13} />} onClick={openPlanCreate}>
                  新建计划
                </Button>
              </div>
              <PlanGrid plans={plans} plotName={plotName} />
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
                  待开始 → 已派工 → 执行中 → 已完成 / 已取消；负责人从员工名单选择。
                </span>
                <Button type="primary" size="small" icon={<Plus size={13} />} onClick={openTaskCreate}>
                  新建任务
                </Button>
              </div>
              <TaskBoard
                tasks={tasks}
                plotName={plotName}
                employeeName={employeeName}
                onAssign={openAssign}
                onMove={(task, status) => void moveTask(task, status)}
                onCancel={cancelTask}
              />
            </div>
          </Tabs.TabPane>

          <Tabs.TabPane
            key="records"
            title={
              <span className={styles.tabTitle}>
                <NotebookPen size={14} />
                用药/施肥
              </span>
            }
          >
            <div className={styles.tabBody}>
              <div className={styles.tabToolbar}>
                <span className={styles.hint}>
                  用药与施肥共用一套记录，按类型区分；操作人从家人名单选择，不硬绑登录账号。
                </span>
                <Button type="primary" size="small" icon={<Plus size={13} />} onClick={openRecordCreate}>
                  新增记录
                </Button>
              </div>
              <WorkRecordList records={records} plotName={plotName} />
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
                  巡园 / 病虫害记录按地块登记，严重度「关注 / 严重」进入巡园关注统计。
                </span>
                <Button type="primary" size="small" icon={<Plus size={13} />} onClick={openScoutingCreate}>
                  新增记录
                </Button>
              </div>
              <ScoutingGrid scoutings={scoutings} plotName={plotName} />
            </div>
          </Tabs.TabPane>
        </Tabs>
      </PanelCard>

      <TasksOverlays
        plots={plots}
        employees={employees}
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
      />
    </div>
  );
}
