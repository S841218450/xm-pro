"use client";

import { Space, Tabs, Tag, Typography } from "antd";

import { ConfigPanel } from "@/features/settings/components/ConfigPanel";
import { LogPanel } from "@/features/settings/components/LogPanel";
import { PlaceholderPanel } from "@/features/settings/components/PlaceholderPanel";
import { TaskPanel } from "@/features/settings/components/TaskPanel";

const { Title, Text } = Typography;

export default function SettingsPage() {
  return (
    <div>
      <Space size={8} align="center">
        <Title level={4} style={{ margin: 0 }}>
          系统设置
        </Title>
        <Tag color="gold">管理员</Tag>
      </Space>
      <div style={{ margin: "4px 0 16px" }}>
        <Text type="secondary">平台级配置，对所有工具生效（当前为 mock 数据）。</Text>
      </div>
      <Tabs
        defaultActiveKey="config"
        items={[
          { key: "config", label: "参数配置", children: <ConfigPanel /> },
          { key: "logs", label: "日志中心", children: <LogPanel /> },
          { key: "tasks", label: "定时任务", children: <TaskPanel /> },
          {
            key: "notify",
            label: "通知渠道",
            children: (
              <PlaceholderPanel
                title="通知渠道"
                description="SMTP / Webhook 配置，供各工具复用，接口已预留。"
              />
            ),
          },
          {
            key: "data",
            label: "数据管理",
            children: (
              <PlaceholderPanel title="数据管理" description="备份、恢复与清理策略，接口已预留。" />
            ),
          },
          {
            key: "about",
            label: "关于系统",
            children: (
              <PlaceholderPanel
                title="关于系统"
                description="版本、构建信息与更新日志，接口已预留。"
              />
            ),
          },
        ]}
      />
    </div>
  );
}
