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
import { createFarm, deleteFarm, listFarms, updateFarm } from "../services";
import type { Farm, FarmInput } from "../types";

const PAGE_SIZE = 10;

interface FarmFormValues {
  name: string;
  area_mu?: number;
  address?: string;
  contact?: string;
}

/** 果园管理：列表/搜索/新建/编辑/软删（M0 主数据闭环）。 */
export function FarmListPage() {
  const { message, modal } = useArcoFeedback();
  const [form] = Form.useForm<FarmFormValues>();
  const [keyword, setKeyword] = useState("");
  const [page, setPage] = useState(1);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Farm | null>(null);
  const [saving, setSaving] = useState(false);

  const { data, loading, refresh } = useRequest(
    () => listFarms({ page, page_size: PAGE_SIZE, keyword }),
    { refreshDeps: [page, keyword] }
  );

  function openCreate() {
    setEditing(null);
    form.resetFields();
    setModalOpen(true);
  }

  function openEdit(record: Farm) {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      name: record.name,
      area_mu: record.area_mu === null ? undefined : Number(record.area_mu),
      address: record.address ?? "",
      contact: record.contact ?? "",
    });
    setModalOpen(true);
  }

  async function handleSubmit() {
    let values: FarmFormValues;
    try {
      values = await form.validate();
    } catch {
      return;
    }
    setSaving(true);
    try {
      const payload: FarmInput = {
        name: values.name,
        area_mu: values.area_mu === undefined ? undefined : values.area_mu.toFixed(2),
        address: values.address || undefined,
        contact: values.contact || undefined,
      };
      if (editing) {
        await updateFarm(editing.id, payload);
        message.success?.("果园已更新");
      } else {
        await createFarm(payload);
        message.success?.("果园已创建");
      }
      setModalOpen(false);
      refresh();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  }

  function confirmDelete(record: Farm) {
    modal.confirm?.({
      title: "删除果园",
      content: `确认删除「${record.name}」？软删后列表不再显示，相关地块需先处理。`,
      okText: "删除",
      okButtonProps: { status: "danger" },
      onOk: async () => {
        try {
          await deleteFarm(record.id);
          message.success?.("已删除");
          refresh();
        } catch (error) {
          message.error?.(error instanceof Error ? error.message : "删除失败");
        }
      },
    });
  }

  const columns: TableProps<Farm>["columns"] = [
    { title: "果园名称", dataIndex: "name" },
    {
      title: "面积（亩）",
      dataIndex: "area_mu",
      width: 120,
      render: (value: string | null) => value ?? "-",
    },
    { title: "地址", dataIndex: "address", render: (value: string | null) => value ?? "-" },
    { title: "联系人", dataIndex: "contact", width: 140, render: (value: string | null) => value ?? "-" },
    {
      title: "创建时间",
      dataIndex: "created_at",
      width: 180,
      render: (value: string) => dayjs(value).format("YYYY-MM-DD HH:mm"),
    },
    {
      title: "操作",
      width: 160,
      render: (_: unknown, record: Farm) => (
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
          <FilterField label="果园名称" active={keyword !== ""} style={{ width: 260 }}>
            <Input.Search
              allowClear
              placeholder="按果园名称搜索"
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
            新建果园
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
        title={editing ? "编辑果园" : "新建果园"}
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
            label="果园名称"
            rules={[{ required: true, message: "请输入果园名称" }]}
          >
            <Input placeholder="如：东山坡果园" maxLength={64} showWordLimit />
          </Form.Item>
          <Form.Item field="area_mu" label="面积（亩）">
            <InputNumber min={0.01} precision={2} placeholder="如 120.50" style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item field="address" label="地址">
            <Input placeholder="果园所在位置" maxLength={255} />
          </Form.Item>
          <Form.Item field="contact" label="联系人">
            <Input placeholder="负责人姓名/电话" maxLength={64} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}