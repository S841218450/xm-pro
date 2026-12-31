import { Button, Space, Switch, Table } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import { RefreshCw, Save } from "lucide-react";
import { useState } from "react";

import { formatTime } from "@orchard/shared/time";

import { useArcoFeedback } from "@/components/arco-feedback";
import { KpiStrip, PanelCard, StatusPill, type PillTone } from "@/components/ui";

import { getMonitorOverview, updateCollectSwitches } from "../services";
import type { MonitorChannel } from "../types";
import styles from "./ConfigCenterPage.module.scss";

const RISK_TONE: Record<string, PillTone> = {
  low: "success",
  medium: "warning",
  high: "danger",
};

const RUN_STATUS_LABEL: Record<string, string> = {
  pending: "排队中",
  running: "运行中",
  succeeded: "成功",
  partial_failed: "部分成功",
  failed: "失败",
  canceled: "已取消",
};

const RUN_STATUS_TONE: Record<string, PillTone> = {
  pending: "neutral",
  running: "primary",
  succeeded: "success",
  partial_failed: "warning",
  failed: "danger",
  canceled: "neutral",
};

function cooldownText(seconds: number | undefined): string {
  if (seconds === undefined || seconds <= 0) return "—";
  if (seconds < 60) return `${seconds} 秒`;
  return `${Math.ceil(seconds / 60)} 分钟`;
}

/** 采集开关：总开关 + 采集器级开关（真实接口 /admin/decision/monitor/*）。 */
export function CollectSwitchTab() {
  const { message } = useArcoFeedback();
  const [enabled, setEnabled] = useState(true);
  const [disabled, setDisabled] = useState<string[]>([]);

  const { data, loading, refresh } = useRequest(getMonitorOverview, {
    onSuccess: (result) => {
      setEnabled(result.enabled);
      setDisabled(result.disabled_collectors);
    },
  });

  const { runAsync: save, loading: saving } = useRequest(updateCollectSwitches, {
    manual: true,
  });

  const channels = data?.channels ?? [];
  const cooldownByCode = new Map(
    (data?.cooldowns ?? []).map((item) => [item.collector_code, item.seconds_left]),
  );
  const dirty =
    !!data &&
    (enabled !== data.enabled ||
      [...disabled].sort().join(",") !== [...data.disabled_collectors].sort().join(","));

  function toggleCollector(code: string, next: boolean) {
    setDisabled((prev) => {
      if (next) return prev.filter((item) => item !== code);
      return prev.includes(code) ? prev : [...prev, code];
    });
  }

  async function handleSave() {
    try {
      await save({ enabled, disabled_collectors: disabled });
      message.success?.("采集开关已保存");
      refresh();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "保存失败");
    }
  }

  const columns: TableProps<MonitorChannel>["columns"] = [
    {
      title: "采集器",
      dataIndex: "name",
      width: 180,
      render: (value: string, record) => (
        <div>
          <div className={styles.collectorName}>{value}</div>
          <div className={styles.collectorCode}>{record.collector_code}</div>
        </div>
      ),
    },
    {
      title: "风险档",
      dataIndex: "risk_level",
      width: 90,
      render: (value: string) => (
        <StatusPill tone={RISK_TONE[value] ?? "neutral"}>{value}</StatusPill>
      ),
    },
    {
      title: "采集状态",
      dataIndex: "enabled",
      width: 110,
      render: (value: boolean, record) => {
        if (!record.available) return <StatusPill tone="neutral">代码停用</StatusPill>;
        return value ? (
          <StatusPill tone="success" dot>
            采集中
          </StatusPill>
        ) : (
          <StatusPill tone="neutral" dot>
            已停用
          </StatusPill>
        );
      },
    },
    {
      title: "最近运行",
      dataIndex: "last_status",
      width: 190,
      render: (value: string | null | undefined, record) => {
        if (!value) return <span className={styles.muted}>—</span>;
        const time = record.last_run_at ? formatTime(record.last_run_at) : "";
        return (
          <Space size={6}>
            <StatusPill tone={RUN_STATUS_TONE[value] ?? "neutral"}>
              {RUN_STATUS_LABEL[value] ?? value}
            </StatusPill>
            <span className={styles.muted}>{time || "—"}</span>
          </Space>
        );
      },
    },
    {
      title: "冷却剩余",
      dataIndex: "collector_code",
      width: 100,
      render: (value: string) => (
        <span className={styles.muted}>{cooldownText(cooldownByCode.get(value))}</span>
      ),
    },
    {
      title: "启用",
      dataIndex: "op",
      width: 80,
      render: (_: unknown, record) => (
        <Switch
          size="small"
          checked={!disabled.includes(record.collector_code)}
          disabled={!record.available}
          onChange={(next) => toggleCollector(record.collector_code, next)}
        />
      ),
    },
  ];

  return (
    <div className={styles.tab}>
      <PanelCard
        flat
        title="采集总开关"
        extra={
          <Switch checked={enabled} onChange={(next) => setEnabled(next)} />
        }
      >
        <div className={styles.switchIntro}>
          <div>
            <div className={styles.switchTitle}>
              总开关
              <StatusPill tone={enabled ? "success" : "neutral"} dot>
                {enabled ? "已开启" : "已关闭"}
              </StatusPill>
            </div>
            <p className={styles.switchDesc}>
              关闭后调度不再入队，worker 会取消排队任务；采集器开关只影响该采集器的入队，
              生效条件为「总开关开启 且 该采集器开启」。
            </p>
          </div>
        </div>
        <KpiStrip
          items={[
            {
              label: "今日任务",
              value: data?.today.runs ?? 0,
              sub: `成功 ${data?.today.succeeded ?? 0} · 部分 ${data?.today.partial ?? 0} · 失败 ${data?.today.failed ?? 0}`,
            },
            { label: "今日运行中", value: data?.today.running ?? 0 },
            {
              label: "近 7 日任务",
              value: data?.week.runs ?? 0,
              sub: `成功 ${data?.week.succeeded ?? 0} · 部分 ${data?.week.partial ?? 0}`,
            },
            { label: "冷却中采集器", value: data?.cooldowns.length ?? 0, unit: "个" },
          ]}
        />
      </PanelCard>

      <PanelCard
        flat
        flush
        title="采集器开关"
        extra={
          <Button size="mini" icon={<RefreshCw size={13} />} onClick={() => refresh()}>
            刷新
          </Button>
        }
      >
        <Table
          rowKey="collector_code"
          size="small"
          loading={loading}
          columns={columns}
          data={channels}
          pagination={false}
        />
      </PanelCard>

      <div className={styles.saveBar}>
        <span className={styles.hint}>
          改动需保存后生效{dirty ? "（有未保存的开关改动）" : ""}
        </span>
        <Space>
          <Button
            disabled={!dirty || saving}
            icon={<RefreshCw size={13} />}
            onClick={() => refresh()}
          >
            重置
          </Button>
          <Button
            type="primary"
            icon={<Save size={13} />}
            loading={saving}
            disabled={!dirty}
            onClick={() => void handleSave()}
          >
            保存开关
          </Button>
        </Space>
      </div>
    </div>
  );
}
