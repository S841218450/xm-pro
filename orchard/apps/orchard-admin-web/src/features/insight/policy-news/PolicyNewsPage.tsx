import { Button, Empty, Pagination, Spin } from "@arco-design/web-react";
import { useDebounce, useRequest } from "ahooks";
import dayjs from "dayjs";
import { ExternalLink, PenLine } from "lucide-react";
import { useMemo, useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";

import { InfoManualDrawer } from "./InfoManualDrawer";
import styles from "./PolicyNewsPage.module.scss";
import block from "../../workbench/page-blocks.module.scss";
import { listInfos, setInfoRead } from "./services";
import type { InfoItem, InfoType } from "./types";

const PAGE_SIZE = 10;

const TYPE_TABS = [
  { key: "all", label: "全部" },
  { key: "policy", label: "政策" },
  { key: "news", label: "资讯" },
  { key: "alarm", label: "预警" },
  { key: "knowledge", label: "知识" },
] as const;

const TYPE_META: Record<string, { label: string; chip: string }> = {
  policy: { label: "政策", chip: block.chipBlue ?? "" },
  news: { label: "资讯", chip: block.chipGreen ?? "" },
  alarm: { label: "预警", chip: block.chipAmber ?? "" },
  knowledge: { label: "知识", chip: block.chipGray ?? "" },
};

/** 来源展示：优先作者（采集器给的来源单位），缺省用链接域名。 */
function sourceText(item: InfoItem): string {
  if (item.author) return item.author;
  try {
    return new URL(item.source_url).host;
  } catch {
    return item.source_url;
  }
}

function publishedText(item: InfoItem): string {
  const at = item.published_at ?? item.first_seen_at;
  return dayjs(at).format("YYYY-MM-DD");
}

const TRANSCRIPT_LABEL: Record<string, string> = {
  pending: "转写待处理",
  running: "转写中…",
  success: "转写完成",
  failed: "转写失败",
  stalled: "转写停滞",
};

/** 转写进度文案（xm-pro 自用：过程可控可追溯）；不是视频条目返回 null。 */
function transcriptText(item: InfoItem): string | null {
  if (!item.transcript_state || item.transcript_state === "not_applicable") return null;
  const label = TRANSCRIPT_LABEL[item.transcript_state] ?? `转写:${item.transcript_state}`;
  if (item.transcript_state !== "success") return label;
  const parts = [label];
  if (item.transcript_source) parts.push(item.transcript_source);
  if (item.transcript_model) parts.push(item.transcript_model);
  if (item.transcript_at) parts.push(dayjs(item.transcript_at).format("MM-DD HH:mm"));
  return parts.join(" · ");
}

/** 市场洞察 · 政策资讯：真实基底数据（类型筛选 + 搜索 + 分页 + 已读标记）。 */
export function PolicyNewsPage() {
  const { message } = useArcoFeedback();
  const [typeTab, setTypeTab] = useState<(typeof TYPE_TABS)[number]["key"]>("all");
  const [keyword, setKeyword] = useState("");
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [manualOpen, setManualOpen] = useState(false);
  const debouncedKeyword = useDebounce(keyword, { wait: 700 });

  const { data, loading, refresh } = useRequest(
    () =>
      listInfos({
        info_type: typeTab === "all" ? undefined : (typeTab as InfoType),
        keyword: debouncedKeyword.trim() || undefined,
        unread_only: unreadOnly,
        page,
        page_size: PAGE_SIZE,
      }),
    {
      refreshDeps: [typeTab, debouncedKeyword, unreadOnly, page],
      onError: (error) =>
        message.error?.(error instanceof Error ? error.message : "加载政策资讯失败"),
    }
  );

  const { loading: marking, runAsync: runSetRead } = useRequest(setInfoRead, {
    manual: true,
  });

  const rows = useMemo(() => data?.list ?? [], [data]);
  const total = data?.total ?? 0;
  const pageUnread = rows.filter((item) => !item.is_read).length;

  async function toggleRead(item: InfoItem) {
    if (marking) return;
    try {
      await runSetRead(item.id, !item.is_read);
      refresh();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "更新已读状态失败");
    }
  }

  return (
    <div className={styles.page}>
      <div className={styles.toolbar}>
        <div className={styles.segRow}>
          {TYPE_TABS.map((tab) => (
            <button
              type="button"
              key={tab.key}
              className={typeTab === tab.key ? styles.segOn : styles.segOff}
              onClick={() => {
                setTypeTab(tab.key);
                setPage(1);
              }}
            >
              {tab.label}
            </button>
          ))}
        </div>
        <input
          className={styles.searchInput}
          placeholder="搜索标题…"
          maxLength={64}
          value={keyword}
          onChange={(event) => {
            setKeyword(event.target.value);
            setPage(1);
          }}
        />
        <button
          type="button"
          className={unreadOnly ? styles.filterOn : styles.filterOff}
          onClick={() => {
            setUnreadOnly((prev) => !prev);
            setPage(1);
          }}
        >
          只看未读
        </button>
        <Button
          size="small"
          icon={<PenLine size={13} />}
          onClick={() => setManualOpen(true)}
        >
          手工录入
        </Button>
        <span className={styles.count}>
          共 {total} 条 · 本页未读 {pageUnread}
        </span>
      </div>

      {loading && rows.length === 0 ? (
        <div className={`${block.card} ${styles.emptyCard}`}>
          <Spin />
        </div>
      ) : rows.length === 0 ? (
        <div className={`${block.card} ${styles.emptyCard}`}>
          <Empty
            description={
              keyword || unreadOnly || typeTab !== "all"
                ? "没有匹配的政策资讯，试试清空筛选条件"
                : "还没有采集到政策资讯：去「采集计划」建一个政务站群计划并触发一轮"
            }
          />
        </div>
      ) : (
        <div className={styles.list}>
          {rows.map((item) => (
            <article
              key={item.id}
              className={`${block.card} ${styles.card} ${item.is_read ? "" : styles.unread}`}
              role="button"
              tabIndex={0}
              title={item.is_read ? "点击标记为未读" : "点击标记为已读"}
              onClick={() => void toggleRead(item)}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault();
                  void toggleRead(item);
                }
              }}
            >
              <div className={styles.cardHead}>
                <span
                  className={`${block.chip} ${
                    TYPE_META[item.info_type]?.chip ?? block.chipGray ?? ""
                  }`}
                >
                  {TYPE_META[item.info_type]?.label ?? item.info_type}
                </span>
                <h3 className={styles.title}>{item.title}</h3>
                {!item.is_read && <span className={styles.readDot} />}
                <a
                  className={styles.originLink}
                  href={item.source_url}
                  target="_blank"
                  rel="noreferrer"
                  onClick={(event) => {
                    event.stopPropagation();
                    if (!item.is_read) void toggleRead(item);
                  }}
                >
                  去原文 <ExternalLink size={12} />
                </a>
              </div>
              {(item.transcript_text || item.summary) ? (
                <p className={styles.summary}>
                  {item.transcript_text ? `${item.transcript_text.slice(0, 200)}…` : item.summary}
                </p>
              ) : null}
              <div className={styles.meta}>
                {sourceText(item)} · {publishedText(item)}
                {transcriptText(item) ? <> · {transcriptText(item)}</> : null}
              </div>
            </article>
          ))}
        </div>
      )}

      {total > PAGE_SIZE && (
        <div className={styles.pager}>
          <Pagination
            size="small"
            current={page}
            pageSize={PAGE_SIZE}
            total={total}
            onChange={(next) => setPage(next)}
          />
        </div>
      )}

      <InfoManualDrawer
        visible={manualOpen}
        onClose={() => setManualOpen(false)}
        onSaved={() => refresh()}
      />
    </div>
  );
}
