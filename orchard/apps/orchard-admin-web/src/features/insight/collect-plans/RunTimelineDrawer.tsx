import { Drawer, Empty, Tag } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import dayjs from "dayjs";

import styles from "./CollectPlansPage.module.scss";
import { getRunDetail } from "./services";
import type { RunEvent } from "./types";

interface RunTimelineDrawerProps {
  runId: string | null;
  onClose: () => void;
}

const STATUS_META: Record<string, { label: string; color: string }> = {
  pending: { label: "排队中", color: "gray" },
  running: { label: "运行中", color: "blue" },
  succeeded: { label: "成功", color: "green" },
  failed: { label: "失败", color: "red" },
  canceled: { label: "已取消", color: "gray" },
};

const LEVEL_COLOR: Record<string, string> = {
  info: "blue",
  warning: "orange",
  error: "red",
};

const TERMINATED_LABEL: Record<string, string> = {
  completed: "正常完成",
  empty_page: "空页提前结束",
  no_target: "无抓取目标",
  daily_cap: "触及每日条目上限",
  max_pages: "达到单关键词页数上限",
  repeat_ratio: "重复率过高停止",
};

function formatTime(value: string | null | undefined): string {
  return value ? dayjs(value).format("YYYY-MM-DD HH:mm:ss") : "-";
}

function levelTagColor(level: string): string {
  return LEVEL_COLOR[level] ?? "gray";
}

/** 执行详情抽屉：job_event 时间线（seq 升序）+ 统计四项 + 终止原因。 */
export function RunTimelineDrawer({ runId, onClose }: RunTimelineDrawerProps) {
  const { data, loading } = useRequest(
    () => getRunDetail(runId ?? ""),
    { ready: Boolean(runId), refreshDeps: [runId] },
  );

  const detail = runId && data && data.id === runId ? data : null;
  const stats = detail?.stats ?? null;
  const status = detail ? (STATUS_META[detail.status] ?? { label: detail.status, color: "gray" }) : null;
  const events: RunEvent[] = [...(detail?.events ?? [])].sort((a, b) => a.seq - b.seq);

  return (
    <Drawer
      visible={Boolean(runId)}
      title="执行详情"
      width={620}
      footer={null}
      unmountOnExit
      onCancel={onClose}
    >
      {!detail && <div className={styles.hint}>{loading ? "加载中…" : "暂无数据"}</div>}
      {detail && (
        <>
          <div className={styles.drawerHead}>
            {status && <Tag color={status.color}>{status.label}</Tag>}
            <span className={styles.timeline__stage}>{detail.type}</span>
            <span className={styles.hint}>{detail.scope_key ?? "-"}</span>
          </div>

          <div className={styles.runMeta}>
            <span>创建：{formatTime(detail.created_at)}</span>
            <span>开始：{formatTime(detail.started_at)}</span>
            <span>结束：{formatTime(detail.finished_at)}</span>
            <span>尝试次数：{detail.attempts}</span>
          </div>

          {detail.error && <div className={styles.runMeta}>错误：{detail.error}</div>}

          <div className={styles.statGrid}>
            <div className={styles.statCell}>
              <span className={styles.statCell__label}>抓取</span>
              <span className={styles.statCell__value}>{stats?.fetched ?? 0}</span>
            </div>
            <div className={styles.statCell}>
              <span className={styles.statCell__label}>新增</span>
              <span className={styles.statCell__value}>{stats?.new ?? 0}</span>
            </div>
            <div className={styles.statCell}>
              <span className={styles.statCell__label}>过滤</span>
              <span className={styles.statCell__value}>{stats?.filtered ?? 0}</span>
            </div>
            <div className={styles.statCell}>
              <span className={styles.statCell__label}>落库</span>
              <span className={styles.statCell__value}>{stats?.persisted ?? 0}</span>
            </div>
          </div>

          <div className={styles.runMeta}>
            <span>
              终止原因：
              {stats?.terminated_by
                ? (TERMINATED_LABEL[stats.terminated_by] ?? stats.terminated_by)
                : "-"}
            </span>
          </div>

          <div className={styles.section__title}>执行事件</div>
          {events.length === 0 ? (
            <Empty description="暂无执行事件" />
          ) : (
            <div className={styles.timeline}>
              {events.map((event) => (
                <div className={styles.timeline__item} key={`${event.seq}-${event.stage}`}>
                  <div className={styles.timeline__seq}>#{event.seq}</div>
                  <div className={styles.timeline__body}>
                    <div className={styles.timeline__head}>
                      <Tag size="small" color={levelTagColor(event.level)}>
                        {event.level}
                      </Tag>
                      <span className={styles.timeline__stage}>{event.stage}</span>
                      <span className={styles.timeline__time}>{formatTime(event.created_at)}</span>
                    </div>
                    <div className={styles.timeline__msg}>{event.message}</div>
                    {event.payload && Object.keys(event.payload).length > 0 && (
                      <pre className={styles.timeline__payload}>
                        {JSON.stringify(event.payload, null, 2)}
                      </pre>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </Drawer>
  );
}
