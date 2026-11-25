"use client";

import { Table, type TableColumnsType, Tag } from "antd";

import { mockActivities } from "../mock";
import type { ActivityItem } from "../types";

const typeMap: Record<ActivityItem["type"], { color: string; label: string }> = {
  login: { color: "blue", label: "登录" },
  action: { color: "purple", label: "操作" },
};

const columns: TableColumnsType<ActivityItem> = [
  { title: "时间", dataIndex: "time", width: 160 },
  {
    title: "类型",
    dataIndex: "type",
    width: 80,
    render: (value: ActivityItem["type"]) => (
      <Tag color={typeMap[value].color}>{typeMap[value].label}</Tag>
    ),
  },
  { title: "内容", dataIndex: "content" },
  { title: "IP", dataIndex: "ip", width: 140 },
  {
    title: "结果",
    dataIndex: "result",
    width: 80,
    render: (value: ActivityItem["result"]) => (
      <Tag color={value === "success" ? "green" : "red"}>
        {value === "success" ? "成功" : "失败"}
      </Tag>
    ),
  },
];

export function ActivityList() {
  return (
    <Table<ActivityItem>
      rowKey="id"
      size="middle"
      columns={columns}
      dataSource={mockActivities}
      pagination={{ pageSize: 5 }}
    />
  );
}
