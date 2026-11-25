"use client";

import {
  App as AntdApp,
  Button,
  Card,
  Form,
  Input,
  Modal,
  Space,
  Table,
  type TableColumnsType,
  Tag,
  Typography,
} from "antd";
import { useMemo, useState } from "react";

import { mockConfigs, namespaceLabel } from "../mock";
import type { ConfigItem, ConfigType } from "../types";

const typeMap: Record<ConfigType, { color: string; label: string }> = {
  text: { color: "default", label: "文本" },
  number: { color: "blue", label: "数字" },
  bool: { color: "green", label: "布尔" },
  secret: { color: "red", label: "敏感" },
};

export function ConfigPanel() {
  const { message } = AntdApp.useApp();
  const [editing, setEditing] = useState<ConfigItem | null>(null);
  const [form] = Form.useForm<{ value: string }>();

  const groups = useMemo(() => {
    const map = new Map<string, ConfigItem[]>();
    for (const item of mockConfigs) {
      const list = map.get(item.namespace) ?? [];
      list.push(item);
      map.set(item.namespace, list);
    }
    return [...map.entries()];
  }, []);

  const openEdit = (item: ConfigItem) => {
    setEditing(item);
    form.setFieldValue("value", item.type === "secret" ? "" : item.value);
  };

  const onOk = () => {
    message.success(`已更新 ${editing?.key}（mock）`);
    setEditing(null);
  };

  const columns: TableColumnsType<ConfigItem> = [
    {
      title: "配置项",
      dataIndex: "key",
      width: 220,
      render: (value: string) => <Typography.Text code>{value}</Typography.Text>,
    },
    {
      title: "当前值",
      dataIndex: "value",
      width: 160,
      render: (value: string, record: ConfigItem) => (record.type === "secret" ? "••••••" : value),
    },
    {
      title: "类型",
      dataIndex: "type",
      width: 90,
      render: (value: ConfigType) => <Tag color={typeMap[value].color}>{typeMap[value].label}</Tag>,
    },
    { title: "说明", dataIndex: "remark" },
    {
      title: "操作",
      width: 80,
      render: (_, record: ConfigItem) => (
        <Button type="link" size="small" style={{ padding: 0 }} onClick={() => openEdit(record)}>
          编辑
        </Button>
      ),
    },
  ];

  return (
    <Space orientation="vertical" size="middle" style={{ width: "100%" }}>
      {groups.map(([namespace, items]) => (
        <Card key={namespace} size="small" title={namespaceLabel[namespace] ?? namespace}>
          <Table<ConfigItem>
            rowKey="id"
            size="small"
            columns={columns}
            dataSource={items}
            pagination={false}
          />
        </Card>
      ))}
      <Modal
        open={!!editing}
        title={`编辑 ${editing?.key ?? ""}`}
        onOk={onOk}
        onCancel={() => setEditing(null)}
        destroyOnHidden
      >
        <Form form={form} layout="vertical">
          <Form.Item name="value" label="新值" rules={[{ required: true, message: "请输入新值" }]}>
            {editing?.type === "secret" ? <Input.Password /> : <Input />}
          </Form.Item>
        </Form>
      </Modal>
    </Space>
  );
}
