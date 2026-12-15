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
import { createCustomer, deleteCustomer, listCustomers, updateCustomer } from "../services";
import { CUSTOMER_LEVEL_LABEL, CUSTOMER_TYPE_LABEL } from "../types";
import type { Customer, CustomerInput, CustomerLevel, CustomerType } from "../types";

const PAGE_SIZE = 10;

const TYPE_OPTIONS = (Object.keys(CUSTOMER_TYPE_LABEL) as CustomerType[]).map((code) => ({
  label: CUSTOMER_TYPE_LABEL[code],
  value: code,
}));

const LEVEL_OPTIONS = (Object.keys(CUSTOMER_LEVEL_LABEL) as CustomerLevel[]).map((code) => ({
  label: `${code} · ${CUSTOMER_LEVEL_LABEL[code]}`,
  value: code,
}));

interface CustomerFormValues {
  name: string;
  phone?: string;
  type: CustomerType;
  level?: CustomerLevel;
}

/** 客户管理：批发/团购/个人与等级，供销售台账引用。 */
export function CustomerListPage() {
  const { message, modal } = useArcoFeedback();
  const [form] = Form.useForm<CustomerFormValues>();
  const [keyword, setKeyword] = useState("");
  const [typeFilter, setTypeFilter] = useState<CustomerType | undefined>(undefined);
  const [page, setPage] = useState(1);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Customer | null>(null);
  const [saving, setSaving] = useState(false);

  const { data, loading, refresh } = useRequest(
    () => listCustomers({ page, page_size: PAGE_SIZE, keyword, type: typeFilter }),
    { refreshDeps: [page, keyword, typeFilter] }
  );

  function openCreate() {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ type: "individual" });
    setModalOpen(true);
  }

  function openEdit(record: Customer) {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      name: record.name,
      phone: record.phone ?? "",
      type: record.type,
      level: record.level ?? undefined,
    });
    setModalOpen(true);
  }

  async function handleSubmit() {
    let values: CustomerFormValues;
    try {
      values = await form.validate();
    } catch {
      return;
    }
    setSaving(true);
    try {
      const payload: CustomerInput = {
        name: values.name,
        phone: values.phone || undefined,
        type: values.type,
        level: values.level,
      };
      if (editing) {
        await updateCustomer(editing.id, payload);
        message.success?.("客户已更新");
      } else {
        await createCustomer(payload);
        message.success?.("客户已创建");
      }
      setModalOpen(false);
      refresh();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  }

  function confirmDelete(record: Customer) {
    modal.confirm?.({
      title: "删除客户",
      content: `确认删除「${record.name}」？软删后列表不再显示。`,
      okText: "删除",
      okButtonProps: { status: "danger" },
      onOk: async () => {
        try {
          await deleteCustomer(record.id);
          message.success?.("已删除");
          refresh();
        } catch (error) {
          message.error?.(error instanceof Error ? error.message : "删除失败");
        }
      },
    });
  }

  const columns: TableProps<Customer>["columns"] = [
    { title: "客户名称", dataIndex: "name" },
    {
      title: "手机号",
      dataIndex: "phone",
      width: 160,
      render: (value: string | null) => value ?? "-",
    },
    {
      title: "类型",
      dataIndex: "type",
      width: 110,
      render: (value: CustomerType) => CUSTOMER_TYPE_LABEL[value] ?? value,
    },
    {
      title: "等级",
      dataIndex: "level",
      width: 110,
      render: (value: CustomerLevel | null) =>
        value === null ? "-" : `${value} · ${CUSTOMER_LEVEL_LABEL[value] ?? value}`,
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
      render: (_: unknown, record: Customer) => (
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
          <FilterField label="客户类型" active={typeFilter !== undefined} style={{ width: 160 }}>
            <Select
              allowClear
              placeholder="按类型筛选"
              options={TYPE_OPTIONS}
              value={typeFilter}
              onChange={(value) => {
                setPage(1);
                setTypeFilter(value as CustomerType | undefined);
              }}
            />
          </FilterField>
          <FilterField label="名称/手机号" active={keyword !== ""} style={{ width: 240 }}>
            <Input.Search
              allowClear
              placeholder="按名称或手机号搜索"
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
            新建客户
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
        title={editing ? "编辑客户" : "新建客户"}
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
            label="客户名称"
            rules={[{ required: true, message: "请输入客户名称" }]}
          >
            <Input placeholder="如：南宁水果批发部" maxLength={64} />
          </Form.Item>
          <Form.Item field="phone" label="手机号">
            <Input placeholder="选填" maxLength={32} />
          </Form.Item>
          <Form.Item field="type" label="类型">
            <Select options={TYPE_OPTIONS} />
          </Form.Item>
          <Form.Item field="level" label="等级">
            <Select allowClear placeholder="选填" options={LEVEL_OPTIONS} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
