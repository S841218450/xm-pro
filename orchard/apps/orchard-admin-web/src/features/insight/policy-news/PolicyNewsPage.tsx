import { ExternalLink } from "lucide-react";
import { useState } from "react";

import { policyNewsList, type InfoType } from "./mock";
import styles from "./PolicyNewsPage.module.scss";
import block from "../../workbench/page-blocks.module.scss";

const TYPE_TABS = ["全部", "政策", "资讯", "预警"] as const;

const TYPE_CHIP: Record<InfoType, string> = {
  政策: block.chipBlue ?? "",
  资讯: block.chipGreen ?? "",
  预警: block.chipAmber ?? "",
};

/** 市场洞察 · 政策资讯：类型筛选 + 关键词搜索 + 卡片列表（已读/未读）。mock 数据。 */
export function PolicyNewsPage() {
  const [typeTab, setTypeTab] = useState<(typeof TYPE_TABS)[number]>("全部");
  const [keyword, setKeyword] = useState("");
  const [readSet, setReadSet] = useState<Set<string>>(
    () => new Set(policyNewsList.filter((n) => n.isRead).map((n) => n.id)),
  );

  const filtered = policyNewsList.filter(
    (n) =>
      (typeTab === "全部" || n.type === typeTab) &&
      (keyword === "" || n.title.includes(keyword) || n.summary.includes(keyword)),
  );
  const unreadCount = policyNewsList.length - readSet.size;

  function markRead(id: string) {
    setReadSet((prev) => new Set(prev).add(id));
  }

  return (
    <div className={styles.page}>
      <div className={styles.toolbar}>
        <div className={styles.segRow}>
          {TYPE_TABS.map((tab) => (
            <button
              type="button"
              key={tab}
              className={typeTab === tab ? styles.segOn : styles.segOff}
              onClick={() => setTypeTab(tab)}
            >
              {tab}
            </button>
          ))}
        </div>
        <input
          className={styles.searchInput}
          placeholder="搜索标题 / 摘要…"
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
        />
        <span className={styles.count}>
          {filtered.length} 条 · 未读 {unreadCount}
        </span>
      </div>

      <div className={styles.list}>
        {filtered.map((item) => (
          <article
            key={item.id}
            className={`${block.card} ${styles.card} ${readSet.has(item.id) ? "" : styles.unread}`}
            onClick={() => markRead(item.id)}
          >
            <div className={styles.cardHead}>
              <span className={`${block.chip} ${TYPE_CHIP[item.type]}`}>{item.type}</span>
              <h3 className={styles.title}>{item.title}</h3>
              {!readSet.has(item.id) && <span className={styles.readDot} />}
              <button type="button" className={styles.originLink}>
                去原文 <ExternalLink size={12} />
              </button>
            </div>
            <p className={styles.summary}>{item.summary}</p>
            <div className={styles.meta}>
              {item.source} · {item.publishedAt}
            </div>
          </article>
        ))}
        {filtered.length === 0 && (
          <div className={`${block.card} ${styles.emptyCard}`}>没有匹配的资讯，试试清空筛选条件</div>
        )}
      </div>
    </div>
  );
}
