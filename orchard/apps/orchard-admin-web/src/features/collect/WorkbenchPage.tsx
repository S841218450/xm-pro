import { Button, Select, Table } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { AlertTriangle, Bell, RotateCcw, ShieldAlert } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";

import { useArcoFeedback } from "@/components/arco-feedback";
import { Chart } from "@/components/Chart/Chart";
import block from "@/features/workbench/page-blocks.module.scss";

import {
  buildCollectTrendOption,
  buildHitRateOption,
  buildSourceBarOption,
} from "./chartOptions";
import { FunnelCard } from "./components/FunnelCard";
import {
  collectAlerts,
  collectTasks,
  funnelByWindow,
  hitRates,
  sourceToday,
  trend7d,
  workerHealths,
  workbenchKpis,
  type AlertLevel,
  type FunnelWindow,
  type TaskStatus,
  type WorkerStatus,
} from "./mock";
import styles from "./collect.module.scss";

const STATUS_DOT: Record<WorkerStatus, string> = {
  正常: styles.dotOk ?? "",
  限流冷却: styles.dotWarn ?? "",
  故障: styles.dotErr ?? "",
  停用: styles.dotOff ?? "",
};

const STATUS_CHIP: Record<WorkerStatus, string> = {
  正常: block.chipGreen ?? "",
  限流冷却: block.chipAmber ?? "",
  故障: block.chipRed ?? "",
  停用: block.chipGray ?? "",
};

const TASK_CHIP: Record<TaskStatus, string> = {
  成功: block.chipGreen ?? "",
  失败: block.chipRed ?? "",
  运行: block.chipBlue ?? "",
  排队: block.chipGray ?? "",
  冷却跳过: block.chipGray ?? "",
};

const LEVEL_CHIP: Record<AlertLevel, string> = {
  P0: block.chipRed ?? "",
  P1: block.chipAmber ?? "",
  P2: block.chipGray ?? "",
};

/** 采集工作台（版 B 驾驶舱）：左主区 KPI/趋势/告警/任务 + 右轨漏斗/命中率/产量/采集器状态。 */
export function WorkbenchPage() {
  const navigate = useNavigate();
  const { message, modal } = useArcoFeedback();
  const [win, setWin] = useState<FunnelWindow>("7d");
  const recentTasks = collectTasks.slice(0, 6);
  // 突出卡只给级别最高的告警（P0 优先）；其余按原顺序展开为时间轴
  const topAlert = [...collectAlerts].sort((a, b) => a.level.localeCompare(b.level))[0];
  const restAlerts = collectAlerts.filter((a) => a.id !== topAlert?.id);

  function rerun(taskId: string, source: string) {
    modal.confirm?.({
      title: "重跑任务",
      content: `立即对「${source}」重新执行一轮采集？风控窗口内将被拒绝。`,
      okText: "重跑",
      onOk: () => {
        message.success?.(`${taskId} 已重新入队（mock）`);
      },
    });
  }

  const taskColumns: TableProps<(typeof collectTasks)[number]>["columns"] = [
    {
      title: "任务号",
      dataIndex: "taskId",
      width: 120,
      render: (v: string) => <span className={styles.mono}>{v}</span>,
    },
    { title: "数据源", dataIndex: "source", width: 150 },
    {
      title: "状态",
      dataIndex: "status",
      width: 90,
      render: (v: TaskStatus, r: (typeof collectTasks)[number]) => (
        <span className={`${block.chip} ${TASK_CHIP[v]}`}>
          {v}
          {r.retries > 0 && ` ·${r.retries}`}
        </span>
      ),
    },
    {
      title: "新增/更新/跳过",
      dataIndex: "stats",
      width: 130,
      render: (_: unknown, r: (typeof collectTasks)[number]) =>
        r.stats ? `${r.stats.added} / ${r.stats.updated} / ${r.stats.skipped}` : "-",
    },
    {
      title: "耗时",
      dataIndex: "durationMs",
      width: 70,
      render: (v: number) => (v > 0 ? `${(v / 1000).toFixed(1)}s` : "-"),
    },
    { title: "入队", dataIndex: "enqueuedAt", width: 90 },
    {
      title: "",
      dataIndex: "op",
      width: 70,
      render: (_: unknown, r: (typeof collectTasks)[number]) => (
        <Button
          size="mini"
          icon={<RotateCcw size={12} />}
          onClick={() => rerun(r.taskId, r.source)}
        >
          重跑
        </Button>
      ),
    },
  ];

  return (
    <div className={styles.bWrap}>
      {/* 左主区 */}
      <div className={styles.bMain}>
        <div className={styles.bKpis}>
          {workbenchKpis.map((k) => (
            <div key={k.label} className={`${block.card} ${block.kpi}`}>
              <div className={block.kpiLabel}>{k.label}</div>
              <div className={block.kpiValue}>
                {k.value}
                {k.unit && <small>{k.unit}</small>}
              </div>
              <div className={block.kpiTrend}>
                {k.trendDir === "up" && <span className={block.numUp}> {k.trend}</span>}
                {k.trendDir === "down" && <span className={block.numDown}> {k.trend}</span>}
                <span className={styles.kpiSub}>{k.sub}</span>
              </div>
            </div>
          ))}
        </div>

        <div className={styles.bCharts}>
          <div className={block.card}>
            <div className={block.cardHeader}>
              <h3>采集量与入库量趋势</h3>
              <span className={styles.cardSub}>近 7 日 · 双序列</span>
            </div>
            <div className={styles.chartPad}>
              <Chart option={buildCollectTrendOption(trend7d)} height={236} />
            </div>
          </div>

          <div className={block.card}>
            <div className={block.cardHeader}>
              <h3>
                <span className={styles.headIcon}>
                  <Bell size={14} />
                </span>
                告警动态
              </h3>
              <span className={styles.cardSub}>P0×1 · P1×2 · P2×1</span>
            </div>
            <div className={styles.alertBody}>
              <div className={styles.glowField} />
              {/* 最高级别告警：玻璃突出卡 */}
              {topAlert && (
                <div
                  className={`${styles.glassAlert} ${
                    topAlert.level === "P0" ? styles.glassP0 : topAlert.level === "P1" ? styles.glassP1 : ""
                  }`}
                >
                  <div className={styles.glassTop}>
                    <span className={`${block.chip} ${LEVEL_CHIP[topAlert.level]}`}>
                      {topAlert.level}
                    </span>
                    <span className={styles.glassTitle}>{topAlert.title}</span>
                    <span className={styles.glassTime}>{topAlert.time}</span>
                  </div>
                  <div className={styles.glassDesc}>{topAlert.detail}</div>
                  <div className={styles.glassOps}>
                    <Button
                      size="mini"
                      type="primary"
                      status={topAlert.level === "P0" ? "danger" : "default"}
                      onClick={() => message.success?.("告警已标记处理（mock）")}
                    >
                      处理告警
                    </Button>
                  </div>
                </div>
              )}
              {/* 其余告警：时间轴展开 */}
              <div className={styles.tlList}>
                {restAlerts.map((a) => (
                  <div key={a.id} className={styles.tlRow}>
                    <span className={styles.tlTime}>{a.time}</span>
                    <span className={styles.tlText}>
                      <span className={`${block.chip} ${LEVEL_CHIP[a.level]}`}>{a.level}</span>
                      {a.title} <small>· {a.detail}</small>
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>

        <div className={block.card}>
          <div className={block.cardHeader}>
            <h3>
              <span className={styles.headIcon}>
                <AlertTriangle size={14} />
              </span>
              近期任务
            </h3>
            <span
              className={styles.cardLink}
              onClick={() => navigate("/collect/tasks")}
            >
              查看全部 →
            </span>
          </div>
          <div className={styles.chartPad}>
            <Table
              rowKey="id"
              size="small"
              columns={taskColumns}
              data={recentTasks}
              pagination={false}
            />
          </div>
        </div>
      </div>

      {/* 右轨：漏斗 / 命中率 / 产量 / 采集器状态 */}
      <div className={styles.bRail}>
        <FunnelCard
          title="清洗漏斗"
          data={funnelByWindow[win]}
          extra={
            <Select
              size="mini"
              value={win}
              style={{ width: 84 }}
              onChange={(v) => setWin(v as FunnelWindow)}
              options={[
                { label: "24 小时", value: "24h" },
                { label: "7 日", value: "7d" },
                { label: "30 日", value: "30d" },
              ]}
            />
          }
        />

        <div className={block.card}>
          <div className={block.cardHeader}>
            <h3>
              <span className={styles.headIcon}>
                <ShieldAlert size={14} />
              </span>
              解析命中率
            </h3>
            <span className={styles.cardSub}>阈值 80%</span>
          </div>
          <div className={styles.chartPad}>
            <Chart option={buildHitRateOption(hitRates)} height={150} />
            <p className={styles.rateTip}>广西站群连续 2 日低于阈值 → 疑似改版</p>
          </div>
        </div>

        <div className={block.card}>
          <div className={block.cardHeader}>
            <h3>今日各源产量</h3>
          </div>
          <div className={styles.chartPad}>
            <Chart option={buildSourceBarOption(sourceToday)} height={132} />
          </div>
        </div>

        <div className={block.card}>
          <div className={block.cardHeader}>
            <h3>采集器状态</h3>
            <span className={styles.cardSub}>2 异常</span>
          </div>
          <div className={styles.srcList}>
            {workerHealths.map((w) => (
              <div
                key={w.id}
                className={styles.srcRow}
                onClick={() => navigate("/collect/tasks")}
              >
                <span className={`${styles.srcDot} ${STATUS_DOT[w.status]}`} />
                <span className={styles.srcName}>{w.name}</span>
                <span className={styles.srcMeta}>
                  <span className={`${block.chip} ${STATUS_CHIP[w.status]}`}>{w.status}</span>
                  <span className={styles.num}>
                    今日 {w.todayCount} · {w.successRate}%
                  </span>
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
