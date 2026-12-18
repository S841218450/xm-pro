import {
  Button,
  DatePicker,
  Drawer,
  Form,
  Input,
  InputNumber,
  Modal,
  Select,
  Space,
} from "@arco-design/web-react";
import type { FormInstance } from "@arco-design/web-react";
import type { Dayjs } from "dayjs";

import {
  SCOUTING_SEVERITY_OPTIONS,
  TASK_TYPE_OPTIONS,
  WORK_RECORD_KIND_OPTIONS,
  type EmployeeRefItem,
  type PlotRefItem,
  type ScoutingSeverity,
  type TaskType,
  type WorkRecordKind,
} from "./types";
import styles from "./TasksPage.module.scss";

export interface PlanFormValues {
  title: string;
  season: string;
  plot_id: string;
  start_at: Dayjs;
  end_at: Dayjs;
  remark?: string;
}

export interface TaskFormValues {
  title: string;
  type: TaskType;
  plot_id: string;
  planned_at: Dayjs;
  assignee_id?: string;
}

export interface AssignFormValues {
  assignee_id: string;
}

export interface RecordFormValues {
  plot_id: string;
  kind: WorkRecordKind;
  material_name: string;
  quantity: number;
  unit: string;
  operator_employee_id?: string;
  operated_at: Dayjs;
  note?: string;
}

export interface ScoutingFormValues {
  plot_id: string;
  found_at: Dayjs;
  issue_type: string;
  severity: ScoutingSeverity;
  note?: string;
}

export interface TasksOverlaysProps {
  plots: PlotRefItem[];
  employees: EmployeeRefItem[];
  planOpen: boolean;
  onClosePlan: () => void;
  planForm: FormInstance<PlanFormValues>;
  onSubmitPlan: () => void;
  taskOpen: boolean;
  onCloseTask: () => void;
  taskForm: FormInstance<TaskFormValues>;
  onSubmitTask: () => void;
  assigning: { id: string; title: string; status: string } | null;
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
}

const PLOT_OPTIONS = (plots: PlotRefItem[]) =>
  plots.map((plot) => ({ label: plot.name, value: plot.id }));

const EMPLOYEE_OPTIONS = (employees: EmployeeRefItem[]) =>
  employees.map((employee) => ({ label: employee.name, value: employee.id }));

/** 生产经营 · 生产计划 / 任务 / 用药施肥 / 巡园记录的表单抽屉（真实接口字段）。 */
export function TasksOverlays(props: TasksOverlaysProps) {
  const {
    plots,
    employees,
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
  } = props;

  const plotOptions = PLOT_OPTIONS(plots);
  const employeeOptions = EMPLOYEE_OPTIONS(employees);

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
            <Input placeholder="如：冬季清园与修剪" maxLength={128} />
          </Form.Item>
          <Form.Item label="季节" field="season" rules={[{ required: true, message: "请填写季节" }]}>
            <Input placeholder="如：2026 冬" maxLength={16} />
          </Form.Item>
          <Form.Item label="地块" field="plot_id" rules={[{ required: true, message: "请选择地块" }]}>
            <Select options={plotOptions} placeholder="请选择地块" />
          </Form.Item>
          <Form.Item label="开始日期" field="start_at" rules={[{ required: true, message: "请选择开始日期" }]}>
            <DatePicker style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item label="结束日期" field="end_at" rules={[{ required: true, message: "请选择结束日期" }]}>
            <DatePicker style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item label="备注" field="remark">
            <Input.TextArea placeholder="选填" maxLength={200} rows={2} />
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
            <Input placeholder="如：北区 2 号 · 分级采收" maxLength={128} />
          </Form.Item>
          <Form.Item label="农事类型" field="type" rules={[{ required: true, message: "请选择农事类型" }]}>
            <Select options={TASK_TYPE_OPTIONS} placeholder="请选择类型" />
          </Form.Item>
          <Form.Item label="地块" field="plot_id" rules={[{ required: true, message: "请选择地块" }]}>
            <Select options={plotOptions} placeholder="请选择地块" />
          </Form.Item>
          <Form.Item label="计划时间" field="planned_at" rules={[{ required: true, message: "请选择计划时间" }]}>
            <DatePicker showTime style={{ width: "100%" }} format="YYYY-MM-DD HH:mm" />
          </Form.Item>
          <Form.Item label="负责人（可稍后派工）" field="assignee_id">
            <Select allowClear options={employeeOptions} placeholder="未指派" />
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
            field="assignee_id"
            rules={[{ required: true, message: "请选择负责人" }]}
          >
            <Select options={employeeOptions} placeholder="请选择负责人" />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title="新增用药/施肥记录"
        visible={recordOpen}
        width={520}
        onCancel={onCloseRecord}
        footer={
          <Space>
            <Button onClick={onCloseRecord}>取消</Button>
            <Button type="primary" onClick={onSubmitRecord}>保存</Button>
          </Space>
        }
      >
        <Form form={recordForm} layout="vertical">
          <Form.Item label="类型" field="kind" rules={[{ required: true, message: "请选择类型" }]}>
            <Select options={WORK_RECORD_KIND_OPTIONS} placeholder="用药 / 施肥" />
          </Form.Item>
          <Form.Item label="地块" field="plot_id" rules={[{ required: true, message: "请选择地块" }]}>
            <Select options={plotOptions} placeholder="请选择地块" />
          </Form.Item>
          <Form.Item
            label={recordForm.getFieldValue("kind") === "fertilizer" ? "肥料名称" : "农药名称"}
            field="material_name"
            rules={[{ required: true, message: "请填写名称" }]}
          >
            <Input placeholder="如：石硫合剂" maxLength={128} />
          </Form.Item>
          <div className={styles.materialRow}>
            <Form.Item label="用量" field="quantity" rules={[{ required: true, message: "请填写用量" }]}>
              <InputNumber min={0.001} step={0.1} precision={3} />
            </Form.Item>
            <Form.Item label="单位" field="unit" rules={[{ required: true, message: "请填写单位" }]}>
              <Input placeholder="kg / L / ml" maxLength={16} />
            </Form.Item>
          </div>
          <Form.Item label="操作时间" field="operated_at" rules={[{ required: true, message: "请选择操作时间" }]}>
            <DatePicker showTime style={{ width: "100%" }} format="YYYY-MM-DD HH:mm" />
          </Form.Item>
          <Form.Item label="操作人" field="operator_employee_id">
            <Select allowClear options={employeeOptions} placeholder="从家人名单选择（选填）" />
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
          <Form.Item label="地块" field="plot_id" rules={[{ required: true, message: "请选择地块" }]}>
            <Select options={plotOptions} placeholder="请选择地块" />
          </Form.Item>
          <Form.Item label="发现时间" field="found_at" rules={[{ required: true, message: "请选择发现时间" }]}>
            <DatePicker showTime style={{ width: "100%" }} format="YYYY-MM-DD HH:mm" />
          </Form.Item>
          <Form.Item label="问题类型" field="issue_type" rules={[{ required: true, message: "请填写问题类型" }]}>
            <Input placeholder="如：叶片褐色斑点 / 虫情 / 日灼" maxLength={64} />
          </Form.Item>
          <Form.Item label="严重度" field="severity" rules={[{ required: true, message: "请选择严重度" }]}>
            <Select options={SCOUTING_SEVERITY_OPTIONS} placeholder="请选择严重度" />
          </Form.Item>
          <Form.Item label="备注" field="note">
            <Input.TextArea placeholder="发生范围、初步判断与处理建议" maxLength={200} rows={3} />
          </Form.Item>
        </Form>
      </Drawer>
    </>
  );
}
