import { Button, Card, Switch, Table, Tabs } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";

import styles from "./AiConfigPage.module.scss";

interface PromptItem {
  id: string;
  name: string;
  version: string;
  updatedAt: string;
  active: boolean;
}

interface McpToolItem {
  id: string;
  name: string;
  desc: string;
  readOnly: boolean;
  enabled: boolean;
}

const PROMPTS: PromptItem[] = [
  { id: "pr1", name: "相关性打分", version: "v3", updatedAt: "12-01", active: true },
  { id: "pr2", name: "每日日报生成", version: "v2", updatedAt: "11-25", active: true },
  { id: "pr3", name: "对话查数（系统提示词）", version: "v1", updatedAt: "11-20", active: true },
];

const PROVIDERS = [
  { id: "pv1", name: "文本模型", model: "gpt-4o-mini（OpenAI 兼容）", active: true },
  { id: "pv2", name: "视觉模型", model: "qwen-vl-plus（病虫害图片转文字/入库）", active: false },
];

const MCP_TOOLS: McpToolItem[] = [
  { id: "t1", name: "plot_list", desc: "查询地块列表与状态", readOnly: true, enabled: true },
  { id: "t2", name: "task_today", desc: "查询今日农事任务", readOnly: true, enabled: true },
  { id: "t3", name: "harvest_summary", desc: "按地块汇总采收量", readOnly: true, enabled: true },
  { id: "t4", name: "price_trend", desc: "查询品类价格时序", readOnly: true, enabled: true },
  { id: "t5", name: "policy_search", desc: "检索政策/资讯摘要", readOnly: true, enabled: true },
  { id: "t6", name: "draft_task", desc: "生成任务草稿（两段式，需人工确认）", readOnly: false, enabled: true },
];

const promptColumns: TableProps<PromptItem>["columns"] = [
  { title: "名称", dataIndex: "name" },
  { title: "版本", dataIndex: "version", width: 80 },
  { title: "更新时间", dataIndex: "updatedAt", width: 100 },
  {
    title: "生效",
    dataIndex: "active",
    width: 80,
    render: (v: boolean) => (v ? "✓" : "-"),
  },
];

/** 系统管理 · AI 配置：提示词版本 / 模型供应商 / MCP 工具开关。mock 数据。 */
export function AiConfigPage() {
  const { message } = useArcoFeedback();
  const [toolList, setToolList] = useState(MCP_TOOLS);

  function setTools(index: number, v: boolean) {
    setToolList((prev) => prev.map((t, i) => (i === index ? { ...t, enabled: v } : t)));
  }

  const toolColumns: TableProps<McpToolItem>["columns"] = [
  { title: "工具", dataIndex: "name", width: 160 },
  { title: "说明", dataIndex: "desc" },
  {
    title: "权限",
    dataIndex: "readOnly",
    width: 90,
    render: (v: boolean) => (v ? "只读" : "草稿写入"),
  },
  {
    title: "启用",
    dataIndex: "enabled",
    width: 80,
    render: (_: unknown, record: McpToolItem, index: number) => (
      <Switch size="small" checked={record.enabled} onChange={(v) => setTools(index, v as boolean)} />
    ),
  },
];


  return (
    <div className={styles.page}>
      <Tabs defaultActiveTab="prompts">
        <Tabs.TabPane key="prompts" title="提示词">
          <Card
            title="提示词版本管理"
            extra={
              <Button size="small" onClick={() => message.info?.("新建提示词 · 后端 ai_prompt 表落地后接入")}>
                新建版本
              </Button>
            }
          >
            <Table rowKey="id" size="small" columns={promptColumns} data={PROMPTS} pagination={false} />
          </Card>
        </Tabs.TabPane>
        <Tabs.TabPane key="providers" title="模型供应商">
          <Card title="llm_provider">
            <div className={styles.providerList}>
              {PROVIDERS.map((p) => (
                <div className={styles.providerRow} key={p.id}>
                  <div>
                    <b className={styles.providerName}>{p.name}</b>
                    <small className={styles.providerModel}>{p.model}</small>
                  </div>
                  <Button size="mini" onClick={() => message.info?.("供应商配置 · 落地后接入编辑")}>
                    配置
                  </Button>
                </div>
              ))}
            </div>
          </Card>
        </Tabs.TabPane>
        <Tabs.TabPane key="mcp" title="MCP 工具">
          <Card title="工具清单（对 AI 暴露的能力面）">
            <Table rowKey="id" size="small" columns={toolColumns} data={toolList} pagination={false} />
          </Card>
        </Tabs.TabPane>
      </Tabs>
    </div>
  );
}
