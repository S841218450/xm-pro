import {
  Button,
  Card,
  Form,
  Input,
  Modal,
  Select,
  Space,
  Table,
} from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import dayjs from "dayjs";
import { Pencil, Plus, RefreshCw, Trash2 } from "lucide-react";
import { useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";
import { FilterField } from "@/components/FilterField/FilterField";

import styles from "../masterdata.module.scss";
import { createEmployee, deleteEmployee, listEmployees, updateEmployee } from "../services";
import { EMPLOYEE_STATUS_LABEL } from "../types";
import type { Employee, EmployeeInput, EmployeeStatus } from "../types";

const PAGE_SIZE = 10;

const STATUS_OPTIONS = (Object.keys(EMPLOYEE_STATUS_LABEL) as EmployeeStatus[]).map((code) => ({
  label: EMPLOYEE_STATUS_LABEL[code],
  value: code,
}));

interface EmployeeFormValues {
  name: string;
  phone?: string;
  role?: string;
  status: EmployeeStatus;
}

/** 员工管理：姓名/手机号/岗位/在职状态，供农事任务派工与执行记录引用。 */
export function EmployeeListPage() {
  const { message, modal } = useArcoFeedback();
  const [form] = Form.useForm<EmployeeFormValues>();
  const [keyword, setKeyword] = useState("");
  const [statusFilter, setStatusFilter] = useState<EmployeeStatus | undefined>(undefined);
  const [page, setPage] = useState(1);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Employee | null>(null);
  const [saving, setSaving] = useState(false);

  const { data, loading, refresh } = useRequest(
    () => listEmployees({ page, page_size: PAGE_SIZE, keyword, status: statusFilter }),
    { refreshDeps: [page, keyword, statusFilter] }
  );

  function openCreate() {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ status: "active" });
    setModalOpen(true);
  }

  function openEdit(record: Employee) {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      name: record.name,
      phone: record.phone ?? "",
      role: record.role ?? "",
      status: record.status,
    });
    setModalOpen(true);
  }

  async function handleSubmit() {
    let values: EmployeeFormValues;
    try {
      values = await form.validate();
    } catch {
      return;
    }
    setSaving(true);
    try {
      const payload: EmployeeInput = {
        name: values.name,
        phone: values.phone || undefined,
        role: values.role || undefined,
        status: values.status,
      };
      if (editing) {
        await updateEmployee(editing.id, payload);
        message.success?.("员工已更新");
      } else {
        await createEmployee(payload);
        message.success?.("员工已创建");
      }
      setModalOpen(false);
      refresh();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  }

  function confirmDelete(record: Employee) {
    modal.confirm?.({
      title: "删除员工",
      content: `确认删除「${record.name}」？软删后列表不再显示。`,
      okText: "删除",
      okButtonProps: { status: "danger" },
      onOk: async () => {
        try {
          await deleteEmployee(record.id);
          message.success?.("已删除");
          refresh();
        } catch (error) {
          message.error?.(error instanceof Error ? error.message : "删除失败");
        }
      },
    });
  }

  const columns: TableProps<Employee>["columns"] = [
    { title: "姓名", dataIndex: "name" },
    {
      title: "手机号",
      dataIndex: "phone",
      width: 160,
      render: (value: string | null) => value ?? "-",
    },
    {
      title: "岗位",
      dataIndex: "role",
      width: 160,
      render: (value: string | null) => value ?? "-",
    },
    {
      title: "状态",
      dataIndex: "status",
      width: 100,
      render: (value: EmployeeStatus) => EMPLOYEE_STATUS_LABEL[value] ?? value,
    },
    {
      title: "创建时间",
      dataIndex: "created_at",
      width: 180,
      render: (value: string) => dayjs(value).format("YYYY-MM-DD HH:mm"),
    },
    {
      title: "操作",
      width: 160,
      render: (_: unknown, record: Employee) => (
        <Space size="small">
          <Button
            type="text"
            size="small"
            icon={<Pencil size={14} />}
            onClick={() => openEdit(record)}
          >
            编辑
          </Button>
          <Button
            type="text"
            size="small"
            status="danger"
            icon={<Trash2 size={14} />}
            onClick={() => confirmDelete(record)}
          >
            删除
          </Button>
        </Space>
      ),
    },
  ];

  return (
    <div className={styles.page}>
      <Card>
        <div className={styles.toolbar}>
          <FilterField
            label="状态"
            active={statusFilter !== undefined}
            style={{ width: 160 }}
          >
            <Select
              allowClear
              placeholder="按状态筛选"
              options={STATUS_OPTIONS}
              value={statusFilter}
              onChange={(value) => {
                setPage(1);
                setStatusFilter(value as EmployeeStatus | undefined);
              }}
            />
          </FilterField>
          <FilterField label="姓名/手机号" active={keyword !== ""} style={{ width: 240 }}>
            <Input.Search
              allowClear
              placeholder="按姓名或手机号搜索"
              onSearch={(value) => {
                setPage(1);
                setKeyword(value.trim());
              }}
            />
          </FilterField>
          <span className={styles.spacer} />
          <Button icon={<RefreshCw size={14} />} onClick={refresh}>
            刷新
          </Button>
          <Button type="primary" icon={<Plus size={14} />} onClick={openCreate}>
            新建员工
          </Button>
        </div>
      </Card>

      <Card>
        <Table
          rowKey="id"
          loading={loading}
          columns={columns}
          data={data?.list ?? []}
          pagination={{
            current: page,
            pageSize: PAGE_SIZE,
            total: data?.total ?? 0,
            showTotal: true,
            onChange: (nextPage) => setPage(nextPage),
          }}
        />
      </Card>

      <Modal
        title={editing ? "编辑员工" : "新建员工"}
        visible={modalOpen}
        onOk={handleSubmit}
        onCancel={() => setModalOpen(false)}
        confirmLoading={saving}
        okText="保存"
        unmountOnExit
      >
        <Form form={form} layout="vertical">
          <Form.Item
            field="name"
            label="姓名"
            rules={[{ required: true, message: "请输入姓名" }]}
          >
            <Input placeholder="如：李四" maxLength={64} />
          </Form.Item>
          <Form.Item field="phone" label="手机号">
            <Input placeholder="选填" maxLength={32} />
          </Form.Item>
          <Form.Item field="role" label="岗位">
            <Input placeholder="如：果树管理 / 临时工 / 技术员" maxLength={32} />
          </Form.Item>
          <Form.Item field="status" label="状态">
            <Select options={STATUS_OPTIONS} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
