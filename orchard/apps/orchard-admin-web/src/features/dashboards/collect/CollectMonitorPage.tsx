import { Button, Card, Switch, Table } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { Plus, RefreshCw } from "lucide-react";
import { useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";
import block from "@/features/workbench/page-blocks.module.scss";

import { collectChannels, jobRuns, type CollectChannel, type JobRunItem } from "./mock";
import styles from "./CollectMonitorPage.module.scss";

const STATUS_CHIP: Record<JobRunItem["status"], string> = {
  成功: block.chipGreen ?? "",
  失败: block.chipRed ?? "",
  跳过: block.chipGray ?? "",
  运行中: block.chipBlue ?? "",
};

const columns: TableProps<JobRunItem>["columns"] = [
  { title: "时间", dataIndex: "time", width: 110 },
  { title: "任务", dataIndex: "channel", width: 110 },
  {
    title: "状态",
    dataIndex: "status",
    width: 90,
    render: (_: unknown, record: JobRunItem) => (
      <span className={`${block.chip} ${STATUS_CHIP[record.status]}`}>{record.status}</span>
    ),
  },
  {
    title: "耗时",
    dataIndex: "durationMs",
    width: 90,
    render: (v: number) => (v > 0 ? `${(v / 1000).toFixed(1)}s` : "-"),
  },
  { title: "错误摘要", dataIndex: "error" },
];

/** 数据展示 · 采集监控：三路采集开关 + 手动触发 + job_run 运行记录。mock 数据。 */
export function CollectMonitorPage() {
  const { message, modal } = useArcoFeedback();
  const [channels, setChannels] = useState(collectChannels);

  function toggleChannel(channel: CollectChannel, next: boolean) {
    setChannels((prev) => prev.map((c) => (c.id === channel.id ? { ...c, enabled: next } : c)));
    message.success?.(`${channel.name}已${next ? "开启" : "关闭"}`);
  }

  function confirmTrigger(channel: CollectChannel) {
    modal.confirm?.({
      title: "手动触发采集",
      content: `立即执行一轮「${channel.name}」？自动调度窗口不受影响。`,
      okText: "触发",
      onOk: () => {
        message.success?.(`${channel.name}任务已入队`);
      },
    });
  }

  return (
    <div className={styles.page}>
      <div className={styles.statusRow}>
        <Card className={styles.statusCard}>
          <div className={styles.statusLabel}>今日任务</div>
          <div className={`${block.kpiValue} ${styles.statusVal}`}>2<small> 轮</small></div>
        </Card>
        <Card className={styles.statusCard}>
          <div className={styles.statusLabel}>近 7 日成功率</div>
          <div className={`${block.kpiValue} ${styles.statusVal}`}>80<small>%</small></div>
        </Card>
        <Card className={styles.statusCard}>
          <div className={styles.statusLabel}>熔断状态</div>
          <div className={styles.statusValRow}>
            <span className={`${block.chip} ${block.chipGreen}`}>正常</span>
            <small className={styles.statusSub}>价格采集冷却已解除</small>
          </div>
        </Card>
      </div>

      <Card title="采集通道">
        <div className={styles.channelList}>
          {channels.map((c) => (
            <div className={styles.channelRow} key={c.id}>
              <div className={styles.channelMain}>
                <b>{c.name}</b>
                <small>{c.desc}</small>
              </div>
              <Button
                size="small"
                type="primary"
                icon={<Plus size={13} />}
                disabled={!c.enabled}
                onClick={() => confirmTrigger(c)}
              >
                手动触发
              </Button>
              <Switch size="small" checked={c.enabled} onChange={(next) => toggleChannel(c, next as boolean)} />
            </div>
          ))}
        </div>
      </Card>

      <Card
        title="采集运行记录（job_run）"
        extra={
          <Button size="small" icon={<RefreshCw size={13} />}>
            刷新
          </Button>
        }
      >
        <Table rowKey="id" size="small" columns={columns} data={jobRuns} pagination={false} />
      </Card>
    </div>
  );
}
