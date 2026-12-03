import { Bot, Lock, Send, Tractor, TrendingUp, Newspaper, AlertTriangle } from "lucide-react";

import { aiRecommendations } from "@/features/workbench/mock";
import styles from "./AssistantPage.module.scss";
import block from "../workbench/page-blocks.module.scss";

const QUICK_QUESTIONS = [
  "本月产量汇总",
  "今天该做什么农事？",
  "红富士最近行情如何？",
  "叶子有褐色斑点怎么办？",
];

/** AI 助手：对话查数据（只读 MCP）+ 两段式草稿确认 + 每日推荐右栏（设计稿 04）。mock 数据。 */
export function AssistantPage() {
  return (
    <div className={styles.layout}>
      <div className={`${block.card} ${styles.chatCard}`}>
        <div className={styles.chatHeader}>
          <b className={styles.chatTitle}>果园小助手</b>
          <span className={block.chipGreen + " " + block.chip}>数据问答模式</span>
          <span className={styles.chatCap}>AI 不会直接修改业务数据 · 草稿需人工确认</span>
        </div>

        <div className={styles.chatBody}>
          <div className={`${styles.msg} ${styles.msgUser}`}>
            <div className={styles.userAvatar}>陈</div>
            <div className={`${styles.bubble} ${styles.bubbleUser}`}>
              对比一下东西两区本月红富士的采收量，再帮我排一个下周的套袋任务草稿
            </div>
          </div>
          <div className={`${styles.msg} ${styles.msgAi}`}>
            <div className={styles.aiAvatar}>
              <Bot size={15} color="#7be394" />
            </div>
            <div className={`${styles.bubble} ${styles.bubbleAi}`}>
              查询结果如下（数据截至今日 08:00）：
              <div className={styles.dataTable}>
                <div className={styles.tableHead}>
                  <span className={styles.cellFlex}>地块</span>
                  <span className={styles.cellRight}>采收量</span>
                  <span className={styles.cellPct}>环比</span>
                </div>
                <div className={styles.tableRow}>
                  <span className={styles.cellFlex}>东区（1/3 号）</span>
                  <span className={`${styles.cellRight} ${styles.mono}`}>12.4 吨</span>
                  <span className={`${styles.cellPct} ${block.numUp}`}>8.2%</span>
                </div>
                <div className={styles.tableRow}>
                  <span className={styles.cellFlex}>西区（1/4 号）</span>
                  <span className={`${styles.cellRight} ${styles.mono}`}>6.2 吨</span>
                  <span className={`${styles.cellPct} ${block.numDown}`}>3.5%</span>
                </div>
              </div>
              <div className={styles.toolRefs}>
                来源工具：
                <span className={styles.dataChip}>harvest_summary</span>
                <span className={styles.dataChip}>plot_list</span>
                （只读）
              </div>
              <div className={styles.draftBox}>
                <b>已生成任务草稿 · 待你确认</b>
                下周一（12-08）09:00 – 12:00 · 东区 1 号 · 红富士套袋补作业 · 王强班组 · 预计 60 亩
                <div className={styles.draftActions}>
                  <button type="button" className={styles.draftOk}>✓ 确认落库</button>
                  <button type="button" className={styles.draftNo}>编辑草稿</button>
                  <button type="button" className={styles.draftNo}>放弃</button>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className={styles.chatInput}>
          <div className={styles.inputBox}>
            <span>输入问题，或发送照片描述病虫害症状…</span>
            <button type="button" className={styles.sendBtn} aria-label="发送">
              <Send size={13} />
            </button>
          </div>
          <div className={styles.quickRow}>
            {QUICK_QUESTIONS.map((q) => (
              <button type="button" key={q} className={styles.quickChip}>{q}</button>
            ))}
          </div>
        </div>
      </div>

      <div className={styles.sideStack}>
        <div className={`${block.card} ${styles.recCard}`}>
          <div className={block.cardHeader}>
            <h3>每日推荐</h3>
            <span className={`${block.chip} ${block.chipGray}`}>12-03 更新</span>
          </div>
          <div className={styles.recList}>
            {aiRecommendations.map((rec) => (
              <div className={styles.recItem} key={rec.id}>
                <div className={styles.recIcon}>
                  {rec.id === "r1" ? <Tractor size={14} /> : <TrendingUp size={14} />}
                </div>
                <div className={styles.recMain}>
                  <b>{rec.title}</b>
                  <small>{rec.detail} · 置信度 {rec.confidence}%</small>
                </div>
                <button type="button" className={styles.recAct}>{rec.action}</button>
              </div>
            ))}
            <div className={styles.recItem}>
              <div className={styles.recIcon}>
                <Newspaper size={14} />
              </div>
              <div className={styles.recMain}>
                <b>新版《苹果园冬季管理技术规程》</b>
                <small>政策资讯 · 已同步到知识库，可向 AI 提问</small>
              </div>
              <button type="button" className={styles.recAct}>去阅读</button>
            </div>
            <div className={styles.recItem}>
              <div className={styles.recIconWarn}>
                <AlertTriangle size={14} />
              </div>
              <div className={styles.recMain}>
                <b>西区采收进度落后计划</b>
                <small>建议增派 1 个班组，可一键生成排产草稿 · 置信度 81%</small>
              </div>
              <button type="button" className={styles.recAct}>生成草稿</button>
            </div>
          </div>
        </div>

        <div className={`${block.card} ${styles.safetyCard}`}>
          <div className={styles.safetyHead}>
            <Lock size={16} color="#00B42A" />
            <b>两段式安全机制</b>
          </div>
          <p className={styles.safetyText}>
            AI 只读查询数据，产出的任务草稿（排产/用药）均需人工确认后才会写入业务数据。
          </p>
        </div>
      </div>
    </div>
  );
}
