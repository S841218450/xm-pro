import { Card, Button, Input, Switch, Table, Tabs } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { useState } from "react";
import { Bell, MessageSquare, Send, Zap } from "lucide-react";

import { useArcoFeedback } from "@/components/arco-feedback";
import block from "@/features/workbench/page-blocks.module.scss";

import {
  pushChannels as initChannels,
  pushRecords,
  pushRules as initRules,
  type PushChannel,
  type PushRecordItem,
  type PushRule,
} from "../mock";
import styles from "./PushCenterPage.module.scss";

const CHANNEL_ICON: Record<PushChannel["id"], React.ReactNode> = {
  feishu: <Send size={16} />,
  wecom: <MessageSquare size={16} />,
  serverchan: <Bell size={16} />,
};

const LEVEL_CHIP: Record<PushRecordItem["level"], string> = {
  P0: block.chipRed ?? "",
  P1: block.chipAmber ?? "",
  P2: block.chipGray ?? "",
};

/* ---------- Tab 1：推送配置 ---------- */
function ChannelSettings() {
  const { message } = useArcoFeedback();
  const [channels, setChannels] = useState<PushChannel[]>(initChannels);

  function patch(id: PushChannel["id"], part: Partial<PushChannel>) {
    setChannels((list) => list.map((c) => (c.id === id ? { ...c, ...part } : c)));
  }

  return (
    <div className={styles.channelGrid}>
      {channels.map((c) => (
        <div key={c.id} className={styles.channelCard}>
          <div className={styles.channelHead}>
            <span className={styles.channelIcon}>{CHANNEL_ICON[c.id]}</span>
            <span className={styles.channelName}>{c.name}</span>
            <Switch
              size="small"
              checked={c.enabled}
              onChange={(v) => patch(c.id, { enabled: v })}
            />
          </div>
          <p className={styles.channelDesc}>{c.desc}</p>
          <div className={styles.channelField}>
            <span className={styles.fieldLabel}>{c.endpointLabel}</span>
            <Input
              size="small"
              value={c.endpoint}
              onChange={(v) => patch(c.id, { endpoint: v })}
              placeholder={`填写${c.endpointLabel}`}
            />
          </div>
          {c.secretLabel && (
            <div className={styles.channelField}>
              <span className={styles.fieldLabel}>{c.secretLabel}</span>
              <Input
                size="small"
                value={c.secret ?? ""}
                onChange={(v) => patch(c.id, { secret: v })}
                placeholder={`填写${c.secretLabel}`}
              />
            </div>
          )}
          <div className={styles.channelFoot}>
            <span className={styles.lastTest}>
              {c.lastTest ? `最近测试：${c.lastTest}` : "未测试"}
            </span>
            <Button
              size="mini"
              icon={<Zap size={12} />}
              onClick={() => message.success?.(`测试消息已发送到「${c.name}」（mock）`)}
            >
              测试
            </Button>
          </div>
        </div>
      ))}
    </div>
  );
}

/* ---------- Tab 2：推送规则 ---------- */
function RuleSettings() {
  const [rules, setRules] = useState<PushRule[]>(initRules);

  const columns: TableProps<PushRule>["columns"] = [
    {
      title: "事件",
      dataIndex: "event",
      width: 160,
      render: (v: string, r: PushRule) => (
        <div>
          <div style={{ fontWeight: 500 }}>{v}</div>
          <div style={{ fontSize: 11, color: "#86909c" }}>{r.desc}</div>
        </div>
      ),
    },
    {
      title: "级别阈值",
      dataIndex: "minLevel",
      width: 100,
      render: (v: PushRule["minLevel"]) => (
        <span className={`${block.chip} ${LEVEL_CHIP[v]}`}>{v}</span>
      ),
    },
    {
      title: "推送渠道",
      dataIndex: "channels",
      render: (v: PushRule["channels"]) => (
        <div className={styles.ruleChannels}>
          {v.map((name) => (
            <span key={name} className={`${block.chip} ${block.chipGreen}`}>
              {name}
            </span>
          ))}
        </div>
      ),
    },
    {
      title: "启用",
      dataIndex: "enabled",
      width: 80,
      render: (v: boolean, r: PushRule) => (
        <Switch
          size="small"
          checked={v}
          onChange={(next) =>
            setRules((list) =>
              list.map((rule) => (rule.id === r.id ? { ...rule, enabled: next } : rule))
            )
          }
        />
      ),
    },
  ];

  return (
    <div>
      <p className={styles.ruleTip}>
        规则决定"什么事件、什么级别阈值时推送到哪些渠道"；渠道的连接配置在「推送配置」维护。
      </p>
      <Table rowKey="id" size="small" columns={columns} data={rules} pagination={false} />
    </div>
  );
}

/* ---------- Tab 3：推送记录 ---------- */
const recordColumns: TableProps<PushRecordItem>["columns"] = [
  { title: "时间", dataIndex: "time", width: 120 },
  { title: "类型", dataIndex: "type", width: 80 },
  {
    title: "级别",
    dataIndex: "level",
    width: 70,
    render: (_: unknown, r: PushRecordItem) => (
      <span className={`${block.chip} ${LEVEL_CHIP[r.level]}`}>{r.level}</span>
    ),
  },
  { title: "渠道", dataIndex: "channel", width: 90 },
  {
    title: "状态",
    dataIndex: "status",
    width: 80,
    render: (v: PushRecordItem["status"]) => (
      <span className={`${block.chip} ${v === "成功" ? block.chipGreen : block.chipRed}`}>
        {v}
      </span>
    ),
  },
  { title: "内容摘要", dataIndex: "content" },
];

/** 系统管理 · 推送中心：渠道配置 / 推送规则 / 推送记录，Tabs 分隔。mock 数据。 */
export function PushCenterPage() {
  return (
    <Card>
      <Tabs defaultActiveTab="channels">
        <Tabs.TabPane title="推送配置" key="channels">
          <ChannelSettings />
        </Tabs.TabPane>
        <Tabs.TabPane title="推送规则" key="rules">
          <RuleSettings />
        </Tabs.TabPane>
        <Tabs.TabPane title="推送记录" key="records">
          <Table
            rowKey="id"
            size="small"
            columns={recordColumns}
            data={pushRecords}
            pagination={false}
          />
        </Tabs.TabPane>
      </Tabs>
    </Card>
  );
}
