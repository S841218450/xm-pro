"use client";

import {
  App as AntdApp,
  Button,
  Drawer,
  Space,
  Switch,
  Table,
  type TableColumnsType,
  Tag,
  Typography,
} from "antd";
import { useState } from "react";

import { mockTaskHistories, mockTasks } from "../mock";
import type { TaskHistoryItem, TaskItem } from "../types";

export function TaskPanel() {
  const { message } = AntdApp.useApp();
  const [historyOf, setHistoryOf] = useState<TaskItem | null>(null);

  const columns: TableColumnsType<TaskItem> = [
    { title: "任务名称", dataIndex: "name", width: 140 },
    {
      title: "所属工具",
      dataIndex: "tool",
      width: 110,
      render: (value: string) => <Tag>{value}</Tag>,
    },
    {
      title: "cron",
      dataIndex: "cron",
      width: 130,
      render: (value: string) => <Typography.Text code>{value}</Typography.Text>,
    },
    { title: "上次执行", dataIndex: "lastRun", width: 150 },
    { title: "下次执行", dataIndex: "nextRun", width: 150 },
    {
      title: "启用",
      dataIndex: "enabled",
      width: 80,
      render: (value: boolean, record: TaskItem) => (
        <Switch
          checked={value}
          onChange={(checked) =>
            message.info(`已${checked ? "启用" : "停用"}「${record.name}」（mock）`)
          }
        />
      ),
    },
    {
      title: "操作",
      width: 160,
      render: (_, record: TaskItem) => (
        <Space size={4}>
          <Button
            type="link"
            size="small"
            style={{ padding: 0 }}
            onClick={() => message.success(`已手动触发「${record.name}」（mock）`)}
          >
            手动触发
          </Button>
          <Button
            type="link"
            size="small"
            style={{ padding: 0 }}
            onClick={() => setHistoryOf(record)}
          >
            执行历史
          </Button>
        </Space>
      ),
    },
  ];

  const historyColumns: TableColumnsType<TaskHistoryItem> = [
    { title: "时间", dataIndex: "time", width: 140 },
    { title: "耗时", dataIndex: "duration", width: 80 },
    {
      title: "结果",
      dataIndex: "result",
      width: 80,
      render: (value: TaskHistoryItem["result"]) => (
        <Tag color={value === "success" ? "green" : "red"}>
          {value === "success" ? "成功" : "失败"}
        </Tag>
      ),
    },
    { title: "详情", dataIndex: "detail" },
  ];

  return (
    <>
      <Table<TaskItem>
        rowKey="id"
        size="middle"
        columns={columns}
        dataSource={mockTasks}
        pagination={false}
      />
      <Drawer
        open={!!historyOf}
        title={`${historyOf?.name ?? ""} · 执行历史`}
        width={560}
        onClose={() => setHistoryOf(null)}
      >
        <Table<TaskHistoryItem>
          rowKey="id"
          size="small"
          columns={historyColumns}
          dataSource={mockTaskHistories.filter((item) => item.taskId === historyOf?.id)}
          pagination={false}
        />
      </Drawer>
    </>
  );
}
