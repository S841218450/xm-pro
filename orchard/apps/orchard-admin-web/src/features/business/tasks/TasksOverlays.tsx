import {
  Button,
  Drawer,
  Form,
  Input,
  InputNumber,
  Modal,
  Select,
  Space,
} from "@arco-design/web-react";
import type { FormInstance } from "@arco-design/web-react";

import {
  PLOT_SELECT_OPTIONS,
  SCOUTING_SEVERITY_OPTIONS,
  TASK_TYPE_OPTIONS,
  TEAM_SELECT_OPTIONS,
  VARIETY_SELECT_OPTIONS,
  type ScoutingSeverity,
  type TaskItem,
  type TaskType,
} from "../mock";
import styles from "./TasksPage.module.scss";

export interface PlanFormValues {
  title: string;
  season: string;
  plot: string;
  variety: string;
  period: string;
}

export interface TaskFormValues {
  title: string;
  type: TaskType;
  plot: string;
  variety: string;
  planTime: string;
  assignee?: string;
}

export interface AssignFormValues {
  assignee: string;
}

export interface RecordFormValues {
  taskTitle: string;
  executedAt: string;
  hours: number;
  operator: string;
  materialName?: string;
  materialQty?: number;
  materialUnit?: string;
  photos: number;
  note?: string;
}

export interface ScoutingFormValues {
  plot: string;
  variety: string;
  foundAt: string;
  issueType: string;
  severity: ScoutingSeverity;
  photos: number;
  note?: string;
}

export interface TasksOverlaysProps {
  planOpen: boolean;
  onClosePlan: () => void;
  planForm: FormInstance<PlanFormValues>;
  onSubmitPlan: () => void;
  taskOpen: boolean;
  onCloseTask: () => void;
  taskForm: FormInstance<TaskFormValues>;
  onSubmitTask: () => void;
  assigning: TaskItem | null;
  onCloseAssign: () => void;
  assignForm: FormInstance<AssignFormValues>;
  onSubmitAssign: () => void;
  recordOpen: boolean;
  onCloseRecord: () => void;
  recordForm: FormInstance<RecordFormValues>;
  onSubmitRecord: () => void;
  scoutingOpen: boolean;
  onCloseScouting: () => void;
  scoutingForm: FormInstance<ScoutingFormValues>;
  onSubmitScouting: () => void;
  tasks: TaskItem[];
}

/** 生产经营 · 生产计划 / 任务 / 执行记录 / 巡园记录的表单抽屉（mock）。 */
export function TasksOverlays(props: TasksOverlaysProps) {
  const {
    planOpen,
    onClosePlan,
    planForm,
    onSubmitPlan,
    taskOpen,
    onCloseTask,
    taskForm,
    onSubmitTask,
    assigning,
    onCloseAssign,
    assignForm,
    onSubmitAssign,
    recordOpen,
    onCloseRecord,
    recordForm,
    onSubmitRecord,
    scoutingOpen,
    onCloseScouting,
    scoutingForm,
    onSubmitScouting,
    tasks,
  } = props;

  return (
    <>
      <Drawer
        title="新建生产计划"
        visible={planOpen}
        width={480}
        onCancel={onClosePlan}
        footer={
          <Space>
            <Button onClick={onClosePlan}>取消</Button>
            <Button type="primary" onClick={onSubmitPlan}>保存</Button>
          </Space>
        }
      >
        <Form form={planForm} layout="vertical">
          <Form.Item label="计划名称" field="title" rules={[{ required: true, message: "请填写计划名称" }]}>
            <Input placeholder="如：2026 冬季清园与修剪" maxLength={64} />
          </Form.Item>
          <Form.Item label="季节" field="season" rules={[{ required: true, message: "请填写季节" }]}>
            <Input placeholder="如：2026 冬" maxLength={16} />
          </Form.Item>
          <Form.Item label="地块" field="plot" rules={[{ required: true, message: "请选择地块" }]}>
            <Select options={PLOT_SELECT_OPTIONS} />
          </Form.Item>
          <Form.Item label="品种" field="variety" rules={[{ required: true, message: "请选择品种" }]}>
            <Select options={VARIETY_SELECT_OPTIONS} />
          </Form.Item>
          <Form.Item label="起止" field="period" rules={[{ required: true, message: "请填写起止时间" }]}>
            <Input placeholder="如：12-20 ~ 12-31" maxLength={32} />
          </Form.Item>
        </Form>
      </Drawer>

      <Drawer
        title="新建农事任务"
        visible={taskOpen}
        width={480}
        onCancel={onCloseTask}
        footer={
          <Space>
            <Button onClick={onCloseTask}>取消</Button>
            <Button type="primary" onClick={onSubmitTask}>保存</Button>
          </Space>
        }
      >
        <Form form={taskForm} layout="vertical">
          <Form.Item label="任务名称" field="title" rules={[{ required: true, message: "请填写任务名称" }]}>
            <Input placeholder="如：北区 2 号 · 红富士分级采收" maxLength={64} />
          </Form.Item>
          <Form.Item label="农事类型" field="type" rules={[{ required: true, message: "请选择农事类型" }]}>
            <Select options={TASK_TYPE_OPTIONS} />
          </Form.Item>
          <Form.Item label="地块" field="plot" rules={[{ required: true, message: "请选择地块" }]}>
            <Select options={PLOT_SELECT_OPTIONS} />
          </Form.Item>
          <Form.Item label="品种" field="variety" rules={[{ required: true, message: "请选择品种" }]}>
            <Select options={VARIETY_SELECT_OPTIONS} />
          </Form.Item>
          <Form.Item label="计划时间" field="planTime" rules={[{ required: true, message: "请填写计划时间" }]}>
            <Input placeholder="如：2026-12-17 09:00" maxLength={32} />
          </Form.Item>
          <Form.Item label="负责人 / 班组（可稍后派工）" field="assignee">
            <Select allowClear options={TEAM_SELECT_OPTIONS} placeholder="未指派" />
          </Form.Item>
        </Form>
      </Drawer>

      <Modal
        title={assigning?.status === "planned" ? "派工" : "改派负责人"}
        visible={!!assigning}
        onCancel={onCloseAssign}
        onOk={onSubmitAssign}
        okText="确认"
      >
        <Form form={assignForm} layout="vertical">
          <Form.Item
            label={`任务：${assigning?.title ?? ""}`}
            field="assignee"
            rules={[{ required: true, message: "请选择负责人 / 班组" }]}
          >
            <Select options={TEAM_SELECT_OPTIONS} />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title="补录执行记录"
        visible={recordOpen}
        width={640}
        onCancel={onCloseRecord}
        footer={
          <Space>
            <Button onClick={onCloseRecord}>取消</Button>
            <Button type="primary" onClick={onSubmitRecord}>保存</Button>
          </Space>
        }
      >
        <Form form={recordForm} layout="vertical">
          <Form.Item label="关联任务" field="taskTitle" rules={[{ required: true, message: "请选择任务" }]}>
            <Select
              options={tasks.map((task) => ({
                label: `${task.title}（${task.plot} · ${task.variety}）`,
                value: task.title,
              }))}
            />
          </Form.Item>
          <Form.Item label="执行时间" field="executedAt" rules={[{ required: true, message: "请填写执行时间" }]}>
            <Input placeholder="如：2026-12-16 15:20" maxLength={32} />
          </Form.Item>
          <Form.Item label="工时（h）" field="hours" rules={[{ required: true, message: "请填写工时" }]}>
            <InputNumber min={0.5} max={24} step={0.5} precision={1} suffix="h" />
          </Form.Item>
          <Form.Item label="执行人" field="operator" rules={[{ required: true, message: "请填写执行人" }]}>
            <Input placeholder="如：王强班组" maxLength={32} />
          </Form.Item>
          <div className={styles.materialRow}>
            <Form.Item label="用料 / 用药名称（可选）" field="materialName">
              <Input placeholder="如：石硫合剂" maxLength={32} />
            </Form.Item>
            <Form.Item label="用量" field="materialQty">
              <InputNumber min={0} precision={2} />
            </Form.Item>
            <Form.Item label="单位" field="materialUnit">
              <Input placeholder="kg" maxLength={8} />
            </Form.Item>
          </div>
          <Form.Item label="照片数" field="photos">
            <InputNumber min={0} max={9} precision={0} />
          </Form.Item>
          <Form.Item label="备注" field="note">
            <Input.TextArea placeholder="现场情况、异常与补充说明" maxLength={200} rows={3} />
          </Form.Item>
        </Form>
      </Drawer>

      <Drawer
        title="新增巡园记录"
        visible={scoutingOpen}
        width={480}
        onCancel={onCloseScouting}
        footer={
          <Space>
            <Button onClick={onCloseScouting}>取消</Button>
            <Button type="primary" onClick={onSubmitScouting}>保存</Button>
          </Space>
        }
      >
        <Form form={scoutingForm} layout="vertical">
          <Form.Item label="地块" field="plot" rules={[{ required: true, message: "请选择地块" }]}>
            <Select options={PLOT_SELECT_OPTIONS} />
          </Form.Item>
          <Form.Item label="品种" field="variety" rules={[{ required: true, message: "请选择品种" }]}>
            <Select options={VARIETY_SELECT_OPTIONS} />
          </Form.Item>
          <Form.Item label="发现时间" field="foundAt" rules={[{ required: true, message: "请填写发现时间" }]}>
            <Input placeholder="如：2026-12-16 16:10" maxLength={32} />
          </Form.Item>
          <Form.Item label="问题类型" field="issueType" rules={[{ required: true, message: "请填写问题类型" }]}>
            <Input placeholder="如：叶片褐色斑点 / 虫情 / 日灼" maxLength={32} />
          </Form.Item>
          <Form.Item label="严重度" field="severity" rules={[{ required: true, message: "请选择严重度" }]}>
            <Select options={SCOUTING_SEVERITY_OPTIONS} />
          </Form.Item>
          <Form.Item label="照片数" field="photos">
            <InputNumber min={0} max={9} precision={0} />
          </Form.Item>
          <Form.Item label="备注" field="note">
            <Input.TextArea placeholder="发生范围、初步判断与处理建议" maxLength={200} rows={3} />
          </Form.Item>
        </Form>
      </Drawer>
    </>
  );
}
