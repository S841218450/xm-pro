import { Button, Drawer, Select, Table, Tabs, Timeline, Card } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { Play, RefreshCw, RotateCcw, Camera } from "lucide-react";
import { useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";
import block from "@/features/workbench/page-blocks.module.scss";

import { FunnelCard } from "./components/FunnelCard";
import {
  collectRecords,
  collectSources,
  collectTasks,
  taskDetailOf,
  type CollectRecord,
  type CollectTask,
  type TaskStatus,
} from "./mock";
import styles from "./collect.module.scss";

const TASK_CHIP: Record<TaskStatus, string> = {
  成功: block.chipGreen ?? "",
  失败: block.chipRed ?? "",
  运行: block.chipBlue ?? "",
  排队: block.chipGray ?? "",
  冷却跳过: block.chipGray ?? "",
};

const TYPE_CHIP: Record<CollectRecord["type"], string> = {
  价格: block.chipAmber ?? "",
  政策: block.chipBlue ?? "",
  资讯: block.chipGreen ?? "",
};

/* ---------- 任务页签 ---------- */
function TaskList() {
  const { message, modal } = useArcoFeedback();
  const [detail, setDetail] = useState<CollectTask | null>(null);
  const [triggerSource, setTriggerSource] = useState<string>();
  const detailData = detail ? taskDetailOf(detail.taskId) : null;

  function confirmTrigger() {
    const src = collectSources.find((s) => s.id === triggerSource);
    if (!src) {
      message.warning?.("请选择要触发的数据源");
      return;
    }
    modal.confirm?.({
      title: "手动触发采集",
      content: `立即对「${src.name}」执行一轮采集（风控最友好模式）？自动调度窗口不受影响。`,
      okText: "触发",
      onOk: () => {
        message.success?.(`${src.name} 任务已入队（mock）`);
      },
    });
  }

  const columns: TableProps<CollectTask>["columns"] = [
    { title: "任务号", dataIndex: "taskId", width: 140, render: (v: string) => <span className={styles.mono}>{v}</span> },
    {
      title: "数据源",
      dataIndex: "source",
      width: 180,
      render: (v: string, r: CollectTask) => (
        <div>
          <div style={{ fontWeight: 500 }}>{v}</div>
          <div style={{ fontSize: 11, color: "#86909c" }}>{r.worker}</div>
        </div>
      ),
    },
    {
      title: "触发",
      dataIndex: "trigger",
      width: 70,
      render: (v: CollectTask["trigger"]) => (
        <span className={`${block.chip} ${v === "手动" ? block.chipBlue : block.chipGray}`}>{v}</span>
      ),
    },
    {
      title: "状态",
      dataIndex: "status",
      width: 90,
      render: (v: TaskStatus, r: CollectTask) => (
        <span className={`${block.chip} ${TASK_CHIP[v]}`}>
          {v}
          {r.retries > 0 && ` ·${r.retries}`}
        </span>
      ),
    },
    {
      title: "增量（新增/更新/跳过）",
      dataIndex: "stats",
      width: 150,
      render: (_: unknown, r: CollectTask) =>
        r.stats ? (
          <span style={{ fontVariantNumeric: "tabular-nums" }}>
            {r.stats.added} / {r.stats.updated} / {r.stats.skipped}
          </span>
        ) : (
          "-"
        ),
    },
    {
      title: "耗时",
      dataIndex: "durationMs",
      width: 80,
      render: (v: number) => (v > 0 ? `${(v / 1000).toFixed(1)}s` : "-"),
    },
    { title: "入队时间", dataIndex: "enqueuedAt", width: 100 },
    {
      title: "操作",
      dataIndex: "op",
      width: 140,
      render: (_: unknown, r: CollectTask) => (
        <div style={{ display: "flex", gap: 8 }}>
          <Button size="mini" onClick={() => setDetail(r)}>
            详情
          </Button>
          <Button
            size="mini"
            icon={<RotateCcw size={12} />}
            onClick={() => message.success?.(`${r.taskId} 已重新入队（mock）`)}
          >
            重跑
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div>
      <div className={styles.triggerBar}>
        <Select
          size="small"
          placeholder="选择数据源"
          style={{ width: 240 }}
          value={triggerSource}
          onChange={setTriggerSource}
          options={collectSources
            .filter((s) => s.enabled && !s.manualOnly)
            .map((s) => ({ label: s.name, value: s.id }))}
        />
        <Button type="primary" size="small" icon={<Play size={13} />} onClick={confirmTrigger}>
          手动触发
        </Button>
      </div>
      <Table rowKey="id" size="small" columns={columns} data={collectTasks} pagination={false} />

      <Drawer
        width={760}
        title={`任务详情 · ${detail?.taskId ?? ""}`}
        visible={!!detail}
        onCancel={() => setDetail(null)}
        footer={null}
      >
        {detail && detailData && (
          <div>
            <div className={styles.detailSection} style={{ marginTop: 0 }}>
              <h4>本轮增量统计</h4>
              <div className={styles.statChips}>
                {detail.stats ? (
                  <>
                    <span className={`${block.chip} ${block.chipGreen}`}>新增 {detail.stats.added}</span>
                    <span className={`${block.chip} ${block.chipBlue}`}>内容更新 {detail.stats.updated}</span>
                    <span className={`${block.chip} ${block.chipGray}`}>未变化跳过 {detail.stats.skipped}</span>
                  </>
                ) : (
                  <span className={`${block.chip} ${block.chipGray}`}>任务未产出统计</span>
                )}
              </div>
            </div>

            <div className={styles.detailSection}>
              <h4>运行时间线</h4>
              <Timeline>
                {detailData.timeline.map((e, i) => (
                  <Timeline.Item
                    key={i}
                    label={e.time}
                    dotColor={i === detailData.timeline.length - 1 ? "green" : "gray"}
                  >
                    <b style={{ fontSize: 12 }}>{e.event}</b>
                    <div style={{ fontSize: 11.5, color: "#86909c" }}>{e.detail}</div>
                  </Timeline.Item>
                ))}
              </Timeline>
            </div>

            <div className={styles.detailSection}>
              <h4>风控事件</h4>
              {detailData.riskEvents.length === 0 ? (
                <span className={`${block.chip} ${block.chipGreen}`}>本轮无风控事件</span>
              ) : (
                detailData.riskEvents.map((e, i) => (
                  <div key={i} className={styles.alertRow}>
                    <span className={`${block.chip} ${block.chipAmber}`}>{e.type}</span>
                    <div className={styles.alertMain}>
                      <div className={styles.alertDetail}>{e.detail}</div>
                    </div>
                    <span className={styles.alertTime}>{e.time}</span>
                  </div>
                ))
              )}
            </div>

            <div className={styles.detailSection}>
              <FunnelCard title="单次清洗漏斗" data={detailData.funnel} />
            </div>

            <div className={styles.detailSection}>
              <Button size="small" icon={<Camera size={13} />}>
                查看样本快照
              </Button>
            </div>
          </div>
        )}
      </Drawer>
    </div>
  );
}

/* ---------- 记录页签 ---------- */
function RecordList() {
  const { message, modal } = useArcoFeedback();

  function reclean(r: CollectRecord) {
    modal.confirm?.({
      title: "重新清洗",
      content: `对原始记录 ${r.rawKey} 按指定规则版本重放？不回源重新请求站点。`,
      okText: "重放",
      onOk: () => {
        message.success?.(`${r.id} 已加入清洗队列（mock）`);
      },
    });
  }

  const columns: TableProps<CollectRecord>["columns"] = [
    { title: "入库时间", dataIndex: "collectedAt", width: 96 },
    {
      title: "类型",
      dataIndex: "type",
      width: 70,
      render: (v: CollectRecord["type"]) => (
        <span className={`${block.chip} ${TYPE_CHIP[v]}`}>{v}</span>
      ),
    },
    { title: "字段摘要", dataIndex: "summary", width: 260, ellipsis: true },
    {
      title: "来源",
      dataIndex: "sourceUrl",
      width: 190,
      render: (v: string) => (
        <a href={v} target="_blank" rel="noreferrer" className={styles.mono} style={{ display: "inline-block", maxWidth: 190, overflow: "hidden", textOverflow: "ellipsis" }}>
          {v}
        </a>
      ),
    },
    {
      title: "raw 指针（SHA-256）",
      dataIndex: "rawKey",
      width: 200,
      render: (v: string, r: CollectRecord) => (
        <span className={styles.rawKey} title={`${v} · sha256:${r.sha256}`}>
          {v} · {r.sha256}
        </span>
      ),
    },
    {
      title: "生效版本",
      dataIndex: "configVersion",
      width: 190,
      render: (_: unknown, r: CollectRecord) => (
        <span className={styles.versionGroup}>
          <span className={`${block.chip} ${block.chipGray}`}>{r.configVersion}</span>
          <span className={`${block.chip} ${block.chipGray}`}>{r.ruleVersion}</span>
        </span>
      ),
    },
    {
      title: "操作",
      dataIndex: "op",
      width: 110,
      render: (_: unknown, r: CollectRecord) => (
        <Button size="mini" icon={<RefreshCw size={12} />} onClick={() => reclean(r)}>
          重新清洗
        </Button>
      ),
    },
  ];

  return <Table rowKey="id" size="small" columns={columns} data={collectRecords} pagination={false} />;
}

/** 采集任务与记录：过程 + 结果。mock 数据。 */
export function TasksPage() {
  return (
    <div className={styles.page}>
      <Card>
        <Tabs defaultActiveTab="tasks">
          <Tabs.TabPane title="任务" key="tasks">
            <TaskList />
          </Tabs.TabPane>
          <Tabs.TabPane title="记录" key="records">
            <RecordList />
          </Tabs.TabPane>
        </Tabs>
      </Card>
    </div>
  );
}
