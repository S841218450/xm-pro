"use client";

import { Input, Table, type TableColumnsType, Tabs, Tag } from "antd";
import { useMemo, useState } from "react";

import { mockAuditLogs, mockLoginLogs, mockRunLogs } from "../mock";
import type { AuditLogItem, LoginLogItem, RunLogLine } from "../types";
import styles from "./LogPanel.module.scss";

const levelColor: Record<RunLogLine["level"], string> = {
  INFO: "blue",
  WARN: "orange",
  ERROR: "red",
};

const resultColumn = {
  title: "结果",
  dataIndex: "result",
  width: 80,
  render: (value: "success" | "fail") => (
    <Tag color={value === "success" ? "green" : "red"}>{value === "success" ? "成功" : "失败"}</Tag>
  ),
};

const auditColumns: TableColumnsType<AuditLogItem> = [
  { title: "时间", dataIndex: "time", width: 160 },
  { title: "用户", dataIndex: "user", width: 100 },
  { title: "动作", dataIndex: "action", width: 100 },
  { title: "对象", dataIndex: "target" },
  { title: "IP", dataIndex: "ip", width: 140 },
  resultColumn,
];

const loginColumns: TableColumnsType<LoginLogItem> = [
  { title: "时间", dataIndex: "time", width: 160 },
  { title: "用户", dataIndex: "user", width: 100 },
  { title: "IP", dataIndex: "ip", width: 140 },
  { title: "UA", dataIndex: "ua", ellipsis: true },
  resultColumn,
];

function AuditTable() {
  const [keyword, setKeyword] = useState("");
  const data = useMemo(
    () =>
      mockAuditLogs.filter(
        (item) =>
          !keyword ||
          `${item.action}${item.target}${item.user}`.toLowerCase().includes(keyword.toLowerCase()),
      ),
    [keyword],
  );

  return (
    <div>
      <Input.Search
        placeholder="搜索动作 / 对象 / 用户"
        allowClear
        style={{ maxWidth: 320, marginBottom: 16 }}
        onChange={(event) => setKeyword(event.target.value)}
      />
      <Table<AuditLogItem>
        rowKey="id"
        size="middle"
        columns={auditColumns}
        dataSource={data}
        pagination={{ pageSize: 5 }}
      />
    </div>
  );
}

function RunLogView() {
  return (
    <div className={styles.log}>
      {mockRunLogs.map((line) => (
        <div key={line.id} className={styles.log__line}>
          <Tag color={levelColor[line.level]} style={{ marginRight: 8 }}>
            {line.level}
          </Tag>
          <span className={styles.log__time}>{line.time}</span>
          {line.text}
        </div>
      ))}
    </div>
  );
}

export function LogPanel() {
  return (
    <Tabs
      defaultActiveKey="audit"
      items={[
        { key: "audit", label: "操作审计", children: <AuditTable /> },
        { key: "run", label: "运行日志", children: <RunLogView /> },
        {
          key: "login",
          label: "登录日志",
          children: (
            <Table<LoginLogItem>
              rowKey="id"
              size="middle"
              columns={loginColumns}
              dataSource={mockLoginLogs}
              pagination={{ pageSize: 5 }}
            />
          ),
        },
      ]}
    />
  );
}
