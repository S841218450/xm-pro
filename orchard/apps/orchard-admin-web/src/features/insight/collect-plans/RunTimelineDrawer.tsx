import {
  Button,
  Drawer,
  Empty,
  Modal,
  Pagination,
  Select,
  Table,
  Tabs,
  Tag,
} from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import dayjs from "dayjs";
import { useState } from "react";

import {
  FAILURE_KIND_LABEL,
  POLL_STEPS,
  TERMINATED_LABEL,
} from "./collectPlansMeta";
import styles from "./CollectPlansPage.module.scss";
import {
  getFileAsset,
  getRunDetail,
  getRunFilters,
  getRunKeywords,
  getRunRaw,
  listRunRaw,
} from "./services";
import type { KeywordProgress, RawItem, RunEvent } from "./types";

interface RunTimelineDrawerProps {
  runId: string | null;
  onClose: () => void;
}

const STATUS_META: Record<string, { label: string; color: string }> = {
  pending: { label: "排队中", color: "gray" },
  running: { label: "运行中", color: "blue" },
  succeeded: { label: "成功", color: "green" },
  partial_failed: { label: "部分成功", color: "orange" },
  failed: { label: "失败", color: "red" },
  canceled: { label: "已取消", color: "gray" },
};

const LEVEL_COLOR: Record<string, string> = {
  info: "blue",
  warning: "orange",
  error: "red",
};

const RAW_PAGE_SIZE = 10;
const RAW_FILTER_OPTIONS = [
  { label: "全部行", value: "" },
  { label: "已被过滤", value: "filtered" },
  { label: "已通过", value: "passed" },
] as const;

type RawFilter = (typeof RAW_FILTER_OPTIONS)[number]["value"];

function formatTime(value: string | null | undefined): string {
  return value ? dayjs(value).format("YYYY-MM-DD HH:mm:ss") : "-";
}

function levelTagColor(level: string): string {
  return LEVEL_COLOR[level] ?? "gray";
}

function filterValue(value: RawFilter): boolean | undefined {
  if (value === "filtered") return true;
  if (value === "passed") return false;
  return undefined;
}

/** 执行详情抽屉：事件时间线 + 关键词进度 + 原始行 + 过滤统计 + 失败快照。 */
export function RunTimelineDrawer({ runId, onClose }: RunTimelineDrawerProps) {
  const [tab, setTab] = useState("events");
  const [rawPage, setRawPage] = useState(1);
  const [rawFilter, setRawFilter] = useState<RawFilter>("");
  const [rawDetailId, setRawDetailId] = useState<string | null>(null);
  const [assetId, setAssetId] = useState<string | null>(null);

  // 跑批中（pending/running）自动轮询：事件、关键词、状态都是同一批数据，终态即停
  const [live, setLive] = useState(false);
  const { data, loading } = useRequest(() => getRunDetail(runId ?? ""), {
    ready: Boolean(runId),
    // live 变化会重启一次请求：进入运行态时拉满轮询，终态时停下
    refreshDeps: [runId, live],
    pollingInterval: live ? POLL_STEPS[0] : undefined,
    pollingWhenHidden: false,
    onSuccess: (res) =>
      setLive(
        res.id === runId && (res.status === "pending" || res.status === "running"),
      ),
  });
  const { data: keywords } = useRequest(() => getRunKeywords(runId ?? ""), {
    ready: Boolean(runId),
    refreshDeps: [runId, live],
    pollingInterval: live ? POLL_STEPS[0] : undefined,
    pollingWhenHidden: false,
  });
  const { data: filterStats } = useRequest(() => getRunFilters(runId ?? ""), {
    ready: Boolean(runId),
    refreshDeps: [runId],
  });
  const { data: rawItems, loading: rawLoading } = useRequest(
    () =>
      listRunRaw(runId ?? "", {
        page: rawPage,
        page_size: RAW_PAGE_SIZE,
        filtered: filterValue(rawFilter),
      }),
    { ready: Boolean(runId) && tab === "raw", refreshDeps: [runId, tab, rawPage, rawFilter] }
  );
  const { data: rawDetail, loading: rawDetailLoading } = useRequest(
    () => getRunRaw(rawDetailId ?? ""),
    { ready: Boolean(rawDetailId), refreshDeps: [rawDetailId] }
  );
  const { data: asset, loading: assetLoading } = useRequest(
    () => getFileAsset(assetId ?? ""),
    { ready: Boolean(assetId), refreshDeps: [assetId] }
  );

  const detail = runId && data && data.id === runId ? data : null;
  const stats = detail?.stats ?? null;
  const status = detail ? (STATUS_META[detail.status] ?? { label: detail.status, color: "gray" }) : null;
  const events: RunEvent[] = [...(detail?.events ?? [])].sort((a, b) => a.seq - b.seq);

  const keywordColumns: TableProps<KeywordProgress>["columns"] = [
    { title: "序号", dataIndex: "seq", width: 60 },
    { title: "关键词", dataIndex: "keyword", width: 160 },
    {
      title: "状态",
      dataIndex: "status",
      width: 90,
      render: (value: string) => <Tag size="small">{value}</Tag>,
    },
    { title: "分页游标", dataIndex: "page_cursor", width: 120 },
    { title: "已抓页数", dataIndex: "pages_fetched", width: 80 },
    { title: "抓取条数", dataIndex: "fetched_count", width: 90 },
  ];

  const rawColumns: TableProps<RawItem>["columns"] = [
    { title: "标题", dataIndex: "title", render: (value: string | null) => value ?? "-" },
    {
      title: "过滤",
      dataIndex: "filtered_by",
      width: 130,
      render: (value: string | null) =>
        value ? <Tag size="small" color="orange">{value}</Tag> : <Tag size="small" color="green">通过</Tag>,
    },
    {
      title: "抓取时间",
      dataIndex: "fetched_at",
      width: 150,
      render: (value: string) => formatTime(value),
    },
  ];

  return (
    <Drawer
      visible={Boolean(runId)}
      title="执行详情"
      width={760}
      footer={null}
      unmountOnExit
      onCancel={onClose}
    >
      {!detail && <div className={styles.hint}>{loading ? "加载中…" : "暂无数据"}</div>}
      {detail && (
        <>
          <div className={styles.drawerHead}>
            {status && (
              <Tag color={status.color}>
                {detail?.status === "partial_failed" && (stats?.failed_pages?.length ?? 0) > 0
                  ? `${status.label}（${stats?.failed_pages?.length} 页失败）`
                  : status.label}
              </Tag>
            )}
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
            {stats?.failure_kind && (
              <span>
                失败分类：{FAILURE_KIND_LABEL[stats.failure_kind] ?? stats.failure_kind}
              </span>
            )}
            {(stats?.failed_pages?.length ?? 0) > 0 && (
              <span>失败页：{stats?.failed_pages?.length} 页</span>
            )}
          </div>

          <Tabs activeTab={tab} onChange={setTab} className={styles.traceTabs}>
            <Tabs.TabPane key="events" title={`事件（${events.length}）`}>
              {events.length === 0 ? (
                <Empty description="暂无执行事件" />
              ) : (
                <div className={styles.timeline}>
                  {events.map((event) => {
                    const linkedAsset = event.payload?.asset_id;
                    return (
                      <div className={styles.timeline__item} key={`${event.seq}-${event.stage}`}>
                        <div className={styles.timeline__seq}>#{event.seq}</div>
                        <div className={styles.timeline__body}>
                          <div className={styles.timeline__head}>
                            <Tag size="small" color={levelTagColor(event.level)}>
                              {event.level}
                            </Tag>
                            <span className={styles.timeline__stage}>{event.stage}</span>
                            {typeof event.payload?.failure_kind === "string" && (
                              <Tag size="small" color="orange">
                                {FAILURE_KIND_LABEL[event.payload.failure_kind] ??
                                  event.payload.failure_kind}
                              </Tag>
                            )}
                            <span className={styles.timeline__time}>
                              {formatTime(event.created_at)}
                            </span>
                          </div>
                          <div className={styles.timeline__msg}>{event.message}</div>
                          {typeof linkedAsset === "string" && (
                            <Button
                              size="mini"
                              type="text"
                              onClick={() => setAssetId(linkedAsset)}
                            >
                              查看失败快照
                            </Button>
                          )}
                          {event.payload && Object.keys(event.payload).length > 0 && (
                            <pre className={styles.timeline__payload}>
                              {JSON.stringify(event.payload, null, 2)}
                            </pre>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </Tabs.TabPane>

            <Tabs.TabPane key="keywords" title={`关键词（${keywords?.length ?? 0}）`}>
              <Table
                rowKey="id"
                size="small"
                columns={keywordColumns}
                data={keywords ?? []}
                pagination={false}
                noDataElement={<Empty description="没有关键词进度" />}
              />
            </Tabs.TabPane>

            <Tabs.TabPane key="raw" title={`原始行（${rawItems?.total ?? 0}）`}>
              <div className={styles.rawToolbar}>
                <Select
                  size="small"
                  style={{ width: 150 }}
                  value={rawFilter}
                  options={RAW_FILTER_OPTIONS.map((option) => ({ ...option }))}
                  onChange={(value) => {
                    setRawFilter(value as RawFilter);
                    setRawPage(1);
                  }}
                />
                <span className={styles.hint}>点行看完整解析 payload</span>
              </div>
              <Table
                rowKey="id"
                size="small"
                loading={rawLoading}
                columns={rawColumns}
                data={rawItems?.list ?? []}
                pagination={false}
                onRow={(record: RawItem) => ({
                  onClick: () => setRawDetailId(record.id),
                })}
                noDataElement={<Empty description="本轮没有原始行" />}
              />
              {(rawItems?.total ?? 0) > RAW_PAGE_SIZE && (
                <div className={styles.rawPager}>
                  <Pagination
                    size="small"
                    current={rawPage}
                    pageSize={RAW_PAGE_SIZE}
                    total={rawItems?.total ?? 0}
                    onChange={(next) => setRawPage(next)}
                  />
                </div>
              )}
            </Tabs.TabPane>

            <Tabs.TabPane key="filters" title="过滤统计">
              {filterStats ? (
                <>
                  <div className={styles.runMeta}>
                    <span>原始行：{filterStats.total}</span>
                    <span>通过：{filterStats.passed}</span>
                    <span>被挡：{filterStats.filtered}</span>
                  </div>
                  <Table
                    rowKey="tag"
                    size="small"
                    columns={[
                      { title: "规则（含版本）", dataIndex: "tag" },
                      { title: "条数", dataIndex: "count", width: 120 },
                    ]}
                    data={filterStats.by_rule}
                    pagination={false}
                    noDataElement={<Empty description="本轮没有被过滤的行" />}
                  />
                </>
              ) : (
                <div className={styles.hint}>加载中…</div>
              )}
            </Tabs.TabPane>
          </Tabs>
        </>
      )}

      <Modal
        visible={Boolean(rawDetailId)}
        title="原始行详情"
        footer={null}
        style={{ width: 720 }}
        onCancel={() => setRawDetailId(null)}
      >
        {rawDetailLoading && <div className={styles.hint}>加载中…</div>}
        {!rawDetailLoading && rawDetail && (
          <>
            <div className={styles.runMeta}>
              <span>来源：{rawDetail.source_url}</span>
              <span>指纹：{rawDetail.fingerprint_algo}:{rawDetail.fingerprint.slice(0, 12)}…</span>
              <span>过滤：{rawDetail.filtered_by ?? "通过"}</span>
            </div>
            <pre className={styles.jsonBlock}>{JSON.stringify(rawDetail.payload, null, 2)}</pre>
          </>
        )}
      </Modal>

      <Modal
        visible={Boolean(assetId)}
        title="失败快照预览"
        footer={null}
        style={{ width: 720 }}
        onCancel={() => setAssetId(null)}
      >
        {assetLoading && <div className={styles.hint}>加载中…</div>}
        {!assetLoading && asset && (
          <>
            <div className={styles.runMeta}>
              <span>类型：{asset.content_type}</span>
              <span>大小：{asset.size_bytes} 字节</span>
              <span>仅预览前 20KB</span>
            </div>
            <pre className={styles.jsonBlock}>{asset.preview ?? "无文本预览"}</pre>
          </>
        )}
      </Modal>
    </Drawer>
  );
}
