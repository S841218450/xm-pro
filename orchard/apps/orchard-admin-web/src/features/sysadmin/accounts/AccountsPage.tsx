import { Button, Card, Table, Tag } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { Plus } from "lucide-react";
import { useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";

import { accounts, type AccountItem } from "../mock";

/** 系统管理 · 账号与角色：成员表格 + 危险确认禁用/启用。mock 数据。 */
export function AccountsPage() {
  const { message, modal } = useArcoFeedback();
  const [list, setList] = useState(accounts);

  function toggleAccount(record: AccountItem, index: number) {
    if (!record.active) {
      setList((prev) => prev.map((a, i) => (i === index ? { ...a, active: true } : a)));
      message.success?.("已启用");
      return;
    }
    modal.confirm?.({
      title: "禁用账号",
      content: `确认禁用「${record.name}（${record.role}）」？禁用后立即退出登录且无法访问系统。`,
      okText: "禁用",
      okButtonProps: { status: "danger" },
      onOk: () => {
        setList((prev) => prev.map((a, i) => (i === index ? { ...a, active: false } : a)));
        message.success?.("已禁用");
      },
    });
  }

  const columns: TableProps<AccountItem>["columns"] = [
    { title: "姓名", dataIndex: "name", width: 120 },
    { title: "角色", dataIndex: "role", width: 100 },
    {
      title: "状态",
      dataIndex: "active",
      width: 90,
      render: (v: boolean) => (
        <Tag size="small" color={v ? "green" : "gray"}>
          {v ? "启用" : "已禁用"}
        </Tag>
      ),
    },
    { title: "最后登录", dataIndex: "lastLogin", width: 130 },
    {
      title: "操作",
      dataIndex: "op",
      render: (_: unknown, record: AccountItem, index: number) => (
        <Button
          size="mini"
          status={record.active ? "danger" : "default"}
          onClick={() => toggleAccount(record, index)}
        >
          {record.active ? "禁用" : "启用"}
        </Button>
      ),
    },
  ];

  return (
    <Card
      title="成员账号"
      extra={
        <Button type="primary" size="small" icon={<Plus size={13} />}>
          新建成员
        </Button>
      }
    >
      <Table rowKey="id" size="small" columns={columns} data={list} pagination={false} />
    </Card>
  );
}
