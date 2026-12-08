import { Button, Drawer, Input, InputNumber, Switch, Table } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { Plus, Zap } from "lucide-react";
import { useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";
import block from "@/features/workbench/page-blocks.module.scss";

import { collectSources, type CollectSource } from "./mock";
import styles from "./collect.module.scss";

const QUEUE_CHIP: Record<CollectSource["queue"], string> = {
  info: block.chipBlue ?? "",
  browser: block.chipAmber ?? "",
};

/** 采集器管理：站点/数据源配置的单一事实源（准备阶段）。mock 数据。 */
export function SourcesPage() {
  const { message } = useArcoFeedback();
  const [sources, setSources] = useState<CollectSource[]>(collectSources);
  const [editing, setEditing] = useState<CollectSource | null>(null);

  function patch(id: string, part: Partial<CollectSource>) {
    setSources((list) => list.map((s) => (s.id === id ? { ...s, ...part } : s)));
  }

  function probe(s: CollectSource) {
    patch(s.id, { probeOk: true, lastProbe: "12-05 09:00（手动探活通过）" });
    message.success?.(`「${s.name}」探活成功（mock）`);
  }

  function saveConfig() {
    message.success?.("配置已保存并生成新版本（mock）");
    setEditing(null);
  }

  const columns: TableProps<CollectSource>["columns"] = [
    {
      title: "站点 / 数据源",
      dataIndex: "name",
      width: 220,
      render: (v: string, r: CollectSource) => (
        <div>
          <div style={{ fontWeight: 500 }}>{v}</div>
          <div style={{ fontSize: 11, color: "#86909c" }}>
            {r.type}
            {r.manualOnly && " · 仅人工录入（验证码红线，不自动采集）"}
          </div>
        </div>
      ),
    },
    {
      title: "队列",
      dataIndex: "queue",
      width: 80,
      render: (v: CollectSource["queue"]) => (
        <span className={`${block.chip} ${QUEUE_CHIP[v]}`}>{v}</span>
      ),
    },
    {
      title: "最近探活",
      dataIndex: "lastProbe",
      width: 150,
      render: (v: string, r: CollectSource) => (
        <span
          className={`${block.chip} ${r.probeOk ? block.chipGreen : block.chipRed}`}
        >
          {v}
        </span>
      ),
    },
    {
      title: "配置版本",
      dataIndex: "configVersion",
      width: 100,
      render: (v: string) => (
        <span className={`${block.chip} ${block.chipGray}`}>{v}</span>
      ),
    },
    {
      title: "启用",
      dataIndex: "enabled",
      width: 70,
      render: (v: boolean, r: CollectSource) => (
        <Switch size="small" checked={v} onChange={(next) => patch(r.id, { enabled: next as boolean })} />
      ),
    },
    {
      title: "操作",
      dataIndex: "op",
      width: 160,
      render: (_: unknown, r: CollectSource) => (
        <div style={{ display: "flex", gap: 8 }}>
          <Button size="mini" icon={<Zap size={12} />} onClick={() => probe(r)}>
            探活
          </Button>
          <Button
            size="mini"
            type="primary"
            disabled={r.manualOnly}
            onClick={() => setEditing(r)}
          >
            参数
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className={styles.page}>
      <Table
        rowKey="id"
        size="small"
        columns={columns}
        data={sources}
        pagination={false}
        expandedRowRender={(r) =>
          r.manualOnly ? (
            <div className={styles.sourceParams}>
              人工录入模式：价格数据由人工在工作台录入，不提供自动采集配置（pfsc 验证码红线）。
            </div>
          ) : (
            <div className={styles.sourceParams}>
              <span>采集窗口 <b>{r.window}</b></span>
              <span>并发 <b>{r.concurrency}</b></span>
              <span>限速 <b>{r.rateLimit}</b></span>
              <span>超时 <b>{r.timeoutS}s</b></span>
              <span>重试 <b>{r.retries} 次</b></span>
              {r.type === "Playwright" && (
                <span>渲染兜底 <b>{r.fallback ? "开启" : "关闭"}</b></span>
              )}
            </div>
          )
        }
      />

      <Drawer width={480} title={`采集参数 · ${editing?.name ?? ""}`} visible={!!editing} onCancel={() => setEditing(null)}>
        {editing && (
          <div>
            <p className={styles.paramHint}>
              每次修改生成新版本号，旧版本只读留存（追溯依据）；回滚 = 启用旧版本。
            </p>
            <div className={styles.paramField}>
              <span className={styles.paramLabel}>采集窗口（cron 窗口语义）</span>
              <Input size="small" defaultValue={editing.window} />
            </div>
            <div className={styles.paramField}>
              <span className={styles.paramLabel}>并发数</span>
              <InputNumber size="small" defaultValue={editing.concurrency} min={1} max={8} />
            </div>
            <div className={styles.paramField}>
              <span className={styles.paramLabel}>UA / Referer / 限速</span>
              <Input size="small" defaultValue={editing.rateLimit} />
            </div>
            <div className={styles.paramField}>
              <span className={styles.paramLabel}>超时（秒）</span>
              <InputNumber size="small" defaultValue={editing.timeoutS} min={5} max={120} />
            </div>
            <div className={styles.paramField}>
              <span className={styles.paramLabel}>重试次数</span>
              <InputNumber size="small" defaultValue={editing.retries} min={0} max={5} />
            </div>
            {editing.type === "Playwright" && (
              <div className={styles.paramField}>
                <span className={styles.paramLabel}>静态解析失败后渲染兜底</span>
                <Switch size="small" defaultChecked={editing.fallback} />
              </div>
            )}
            <div className={styles.versionList}>
              <div className={styles.versionRow}>
                <span className={`${block.chip} ${block.chipGray}`}>{editing.configVersion}</span>
                <span>当前生效 · 窗口 {editing.window}</span>
              </div>
              <div className={styles.versionRow}>
                <span className={`${block.chip} ${block.chipGray}`}>源配置 V{Math.max(1, parseInt(editing.configVersion.slice(-1), 10) - 1)}</span>
                <span>旧版本（只读）</span>
                <Button size="mini" className={styles.versionActive} onClick={saveConfig}>
                  回滚到此版
                </Button>
              </div>
            </div>
            <Button
              type="primary"
              size="small"
              icon={<Plus size={13} />}
              style={{ marginTop: 16 }}
              onClick={saveConfig}
            >
              保存并生成新版本
            </Button>
          </div>
        )}
      </Drawer>
    </div>
  );
}
