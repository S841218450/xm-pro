import { Tabs } from "@arco-design/web-react";
import { Bot, ChevronRight, Send } from "lucide-react";
import type { ComponentType } from "react";
import { useNavigate } from "react-router";

import { PanelCard } from "@/components/ui";
import { ParamsPage } from "@/features/sysadmin/params/ParamsPage";

import { KeywordGroups } from "./KeywordGroups";
import styles from "./ConfigCenterPage.module.scss";
import { CollectSwitchTab } from "./CollectSwitchTab";
import { CollectorSpecTab } from "./CollectorSpecTab";

interface EntryItem {
  key: string;
  title: string;
  desc: string;
  path: string;
  icon: ComponentType<{ size?: number | string }>;
}

const ENTRIES: EntryItem[] = [
  {
    key: "push",
    title: "推送中心",
    desc: "飞书 / 企业微信 / Server酱 渠道配置，P0–P2 告警与每日行情日报规则。",
    path: "/sysadmin/push",
    icon: Send,
  },
  {
    key: "ai",
    title: "AI 配置",
    desc: "提示词版本、模型供应商与 MCP 工具开关（一问一答只读边界）。",
    path: "/sysadmin/ai-config",
    icon: Bot,
  },
];

/** 推送与 AI 配置入口：只做聚合导航，不重复实现已有页面。 */
function EntryTab() {
  const navigate = useNavigate();

  return (
    <PanelCard flat title="推送与 AI 配置">
      <p className={styles.hint}>
        渠道与提示词的维护仍在原页面进行，这里只做配置中心内的统一入口。
      </p>
      <div className={styles.entryGrid}>
        {ENTRIES.map((entry) => {
          const Icon = entry.icon;
          return (
            <button
              key={entry.key}
              type="button"
              className={styles.entryCard}
              onClick={() => navigate(entry.path)}
            >
              <span className={styles.entryIcon}>
                <Icon size={17} />
              </span>
              <span className={styles.entryBody}>
                <span className={styles.entryTitle}>{entry.title}</span>
                <span className={styles.entryDesc}>{entry.desc}</span>
              </span>
              <ChevronRight size={16} className={styles.entryLink} />
            </button>
          );
        })}
      </div>
    </PanelCard>
  );
}

/** 采集管理 · 配置中心：采集开关、采集器能力、调度参数、关键词库与推送/AI 入口。 */
export function ConfigCenterPage() {
  return (
    <div className={styles.page}>
      <Tabs defaultActiveTab="switches">
        <Tabs.TabPane key="switches" title="采集开关">
          <CollectSwitchTab />
        </Tabs.TabPane>
        <Tabs.TabPane key="collectors" title="采集器配置">
          <CollectorSpecTab />
        </Tabs.TabPane>
        <Tabs.TabPane key="schedule" title="调度与系统参数">
          <ParamsPage />
        </Tabs.TabPane>
        <Tabs.TabPane key="keywords" title="关键词库">
          <PanelCard flat flush>
            <p className={styles.hint} style={{ padding: "8px 14px" }}>
              关键词配置后端接口尚未接入：当前为示意数据，编辑不会持久化。
            </p>
            <KeywordGroups />
          </PanelCard>
        </Tabs.TabPane>
        <Tabs.TabPane key="entry" title="推送与 AI 配置">
          <EntryTab />
        </Tabs.TabPane>
      </Tabs>
    </div>
  );
}
