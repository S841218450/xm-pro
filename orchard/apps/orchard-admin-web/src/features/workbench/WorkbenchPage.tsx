import { Bot, CheckCircle2, Tractor } from "lucide-react";
import dayjs from "dayjs";

import { AssistantDock } from "@/components/AssistantDock/AssistantDock";

import {
  aiRecommendations,
  workbenchKpis,
  workbenchTasks,
} from "./mock";
import styles from "./WorkbenchPage.module.scss";
import block from "./page-blocks.module.scss";

const TASK_CHIP: Record<string, string> = {
  执行中: block.chipGreen ?? "",
  待开始: block.chipAmber ?? "",
  已完成: block.chipGray ?? "",
};

const CHIP_TONE_CLASS: Record<NonNullable<(typeof workbenchKpis)[number]["chip"]>["tone"], string> = {
  green: block.chipGreen ?? "",
  amber: block.chipAmber ?? "",
  red: block.chipRed ?? "",
  gray: block.chipGray ?? "",
  blue: block.chipBlue ?? "",
};

const WEEKDAYS = ["星期日", "星期一", "星期二", "星期三", "星期四", "星期五", "星期六"];

/** 工作台首页：轻量首页 + 五大类导航入口 + AI 每日推荐 + 全局悬浮知识问答（设计稿 01）。 */
export function WorkbenchPage() {
  const now = dayjs();

  return (
    <div className={styles.page}>
      <div className={styles.hero}>
        <div className={styles.heroMark}>
          <Tractor size={22} color="#fff" />
        </div>
        <div>
          <h2>早上好，陈果园</h2>
          <p>今日 3 条农事任务待执行 · 昨夜采集任务全部正常 · AI 有 {aiRecommendations.length} 条新推荐</p>
        </div>
        <div className={styles.heroDate}>
          <div className={styles.heroDay}>{now.format("MM.DD")}</div>
          <div className={styles.heroWeek}>
            {WEEKDAYS[now.day()]} · 晴 12°C 适宜采收
          </div>
        </div>
      </div>

      <div className={styles.kpiRow}>
        {workbenchKpis.map((kpi) => (
          <div className={`${block.card} ${block.kpi}`} key={kpi.label}>
            <div className={block.kpiLabel}>
              {kpi.label}
              {kpi.chip && (
                <span className={CHIP_TONE_CLASS[kpi.chip.tone] ?? block.chipGray}>
                  {kpi.chip.text}
                </span>
              )}
            </div>
            <div className={block.kpiValue}>
              {kpi.value}
              {kpi.unit && <small>{kpi.unit}</small>}
            </div>
            {kpi.trend && (
              <div
                className={`${block.kpiTrend} ${
                  kpi.trend.tone === "up" ? block.numUp : kpi.trend.tone === "down" ? block.numDown : block.trendFlat
                }`}
              >
                {kpi.trend.text}
              </div>
            )}
          </div>
        ))}
      </div>

      <div className={styles.grid}>
        <div className={block.card}>
          <div className={block.cardHeader}>
            <h3>今日农事任务</h3>
            <button type="button" className={block.moreLink}>全部任务 →</button>
          </div>
          <div className={styles.taskList}>
            {workbenchTasks.map((task) => (
              <div className={styles.taskRow} key={task.id}>
                <div className={styles.taskIcon}>
                  {task.status === "已完成" ? <CheckCircle2 size={15} /> : <Tractor size={15} />}
                </div>
                <div className={styles.taskMain}>
                  <b>{task.title}</b>
                  <small>{task.meta}</small>
                </div>
                <span className={`${block.chip} ${TASK_CHIP[task.status] ?? block.chipGray}`}>{task.status}</span>
              </div>
            ))}
          </div>
        </div>

        <div className={`${block.card} ${styles.aiCard}`}>
          <div className={block.cardHeader}>
            <h3>AI 每日推荐</h3>
            <button type="button" className={block.moreLink}>进入助手 →</button>
          </div>
          <div className={styles.aiRec}>
            {aiRecommendations.map((rec) => (
              <div className={styles.aiRecItem} key={rec.id}>
                <span className={styles.aiStar}>★</span>
                <div>
                  <b>{rec.title}</b>
                  {rec.detail}
                  <small>
                    置信度 {rec.confidence}% · 依据：{rec.id === "r1" ? "地块产量数据 + 未来一周天气" : "产地行情时序"}
                  </small>
                </div>
              </div>
            ))}
          </div>
          <div className={styles.aiInput}>
            <Bot size={14} />
            问一问：本月哪个地块产量最高？
            <span className={styles.aiGo}>发送</span>
          </div>
        </div>
      </div>

      <AssistantDock />
    </div>
  );
}
