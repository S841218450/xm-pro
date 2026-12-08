import {
  Button,
  Card,
  Form,
  Input,
  InputNumber,
  Modal,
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
import { createVariety, deleteVariety, listVarieties, updateVariety } from "../services";
import type { Variety, VarietyInput } from "../types";

const PAGE_SIZE = 10;

interface VarietyFormValues {
  name: string;
  category?: string;
  maturity_days?: number;
  remark?: string;
}

/** 品种管理：名称/品类/成熟期/备注，供种植批次与采收批次引用。 */
export function VarietyListPage() {
  const { message, modal } = useArcoFeedback();
  const [form] = Form.useForm<VarietyFormValues>();
  const [keyword, setKeyword] = useState("");
  const [page, setPage] = useState(1);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Variety | null>(null);
  const [saving, setSaving] = useState(false);

  const { data, loading, refresh } = useRequest(
    () => listVarieties({ page, page_size: PAGE_SIZE, keyword }),
    { refreshDeps: [page, keyword] }
  );

  function openCreate() {
    setEditing(null);
    form.resetFields();
    setModalOpen(true);
  }

  function openEdit(record: Variety) {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      name: record.name,
      category: record.category ?? "",
      maturity_days: record.maturity_days ?? undefined,
      remark: record.remark ?? "",
    });
    setModalOpen(true);
  }

  async function handleSubmit() {
    let values: VarietyFormValues;
    try {
      values = await form.validate();
    } catch {
      return;
    }
    setSaving(true);
    try {
      const payload: VarietyInput = {
        name: values.name,
        category: values.category || undefined,
        maturity_days: values.maturity_days,
        remark: values.remark || undefined,
      };
      if (editing) {
        await updateVariety(editing.id, payload);
        message.success?.("品种已更新");
      } else {
        await createVariety(payload);
        message.success?.("品种已创建");
      }
      setModalOpen(false);
      refresh();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  }

  function confirmDelete(record: Variety) {
    modal.confirm?.({
      title: "删除品种",
      content: `确认删除「${record.name}」？软删后列表不再显示。`,
      okText: "删除",
      okButtonProps: { status: "danger" },
      onOk: async () => {
        try {
          await deleteVariety(record.id);
          message.success?.("已删除");
          refresh();
        } catch (error) {
          message.error?.(error instanceof Error ? error.message : "删除失败");
        }
      },
    });
  }

  const columns: TableProps<Variety>["columns"] = [
    { title: "品种名称", dataIndex: "name" },
    { title: "品类", dataIndex: "category", width: 140, render: (value: string | null) => value ?? "-" },
    {
      title: "成熟期（天）",
      dataIndex: "maturity_days",
      width: 140,
      render: (value: number | null) => (value === null ? "-" : value),
    },
    { title: "备注", dataIndex: "remark", render: (value: string | null) => value ?? "-" },
    {
      title: "创建时间",
      dataIndex: "created_at",
      width: 180,
      render: (value: string) => dayjs(value).format("YYYY-MM-DD HH:mm"),
    },
    {
      title: "操作",
      width: 160,
      render: (_: unknown, record: Variety) => (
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
          <FilterField label="品种名称" active={keyword !== ""} style={{ width: 260 }}>
            <Input.Search
              allowClear
              placeholder="按品种名称搜索"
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
            新建品种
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
        title={editing ? "编辑品种" : "新建品种"}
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
            label="品种名称"
            rules={[{ required: true, message: "请输入品种名称" }]}
          >
            <Input placeholder="如：红富士" maxLength={64} />
          </Form.Item>
          <Form.Item field="category" label="品类">
            <Input placeholder="如：仁果/核果/柑橘" maxLength={32} />
          </Form.Item>
          <Form.Item field="maturity_days" label="成熟期（天）">
            <InputNumber min={1} max={3650} precision={0} placeholder="如 180" style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item field="remark" label="备注">
            <Input placeholder="特性、适宜地区等" maxLength={255} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}