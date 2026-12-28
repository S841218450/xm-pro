import { Input, Select } from "@arco-design/web-react";
import { Check } from "lucide-react";

import { StatusPill } from "@/components/ui";
import { pacingText } from "@/features/insight/collect-plans/planFormHelpers";
import type { CollectorOut, PlanMode } from "@/features/insight/collect-plans/types";

import {
  AGRI_CATEGORIES,
  AGRI_VARIETIES,
  mergeKeywords,
  NEWS_DIRECTIONS,
  ORIGINS,
  POLICY_LEVELS,
  POLICY_TOPICS,
  PRODUCE_PRODUCTS,
  WEATHER_DISTRICTS,
  WEATHER_TYPES,
  type DraftSubtask,
  type TargetConfig,
} from "./sourceTaskMeta";
import styles from "./collect.module.scss";

function toOptions(items: string[]) {
  return items.map((item) => ({ label: item, value: item }));
}

/** 新建采集任务的目标选择：业务基调由后端下发，函数只做采集器筛选。 */
export function TargetStep({
  name,
  onName,
  target,
  onTarget,
  options,
  config,
  onConfig,
}: {
  name: string;
  onName: (value: string) => void;
  target: string;
  onTarget: (value: string) => void;
  options: { value: string; label: string; desc: string }[];
  config: TargetConfig;
  onConfig: (patch: Partial<TargetConfig>) => void;
}) {
  return (
    <div className={styles.wizardSection}>
      <div className={styles.fieldBlock}>
        <label>任务名称</label>
        <Input
          value={name}
          maxLength={60}
          showWordLimit
          placeholder="例如：广西砂糖橘价格 · 周度补全"
          onChange={onName}
        />
      </div>
      <div className={styles.fieldBlock}>
        <label>采集目标</label>
        <div className={styles.targetGrid}>
          {options.map((option) => (
            <button
              key={option.value}
              type="button"
              className={`${styles.targetItem} ${
                target === option.value ? styles.targetItemOn : ""
              }`}
              onClick={() => onTarget(option.value)}
            >
              <span className={styles.targetTitle}>{option.label}</span>
              <span className={styles.targetDesc}>{option.desc}</span>
            </button>
          ))}
        </div>
      </div>

      {target === "produce_price" && (
        <div className={styles.formGrid}>
          <div className={styles.fieldBlock}>
            <label>产品（可多选）</label>
            <Select
              mode="multiple"
              allowClear
              value={config.products}
              options={toOptions(PRODUCE_PRODUCTS)}
              placeholder="选择要采集的农产品"
              onChange={(value) => onConfig({ products: value as string[] })}
            />
          </div>
          <div className={styles.fieldBlock}>
            <label>产地 / 地区（可多选）</label>
            <Select
              mode="multiple"
              allowClear
              value={config.origins}
              options={toOptions(ORIGINS)}
              placeholder="选择产地或销地"
              onChange={(value) => onConfig({ origins: value as string[] })}
            />
          </div>
        </div>
      )}

      {target === "agri_input" && (
        <div className={styles.formGrid}>
          <div className={styles.fieldBlock}>
            <label>农资类型</label>
            <Select
              allowClear
              value={config.agriCategory || undefined}
              options={toOptions(AGRI_CATEGORIES)}
              placeholder="化肥 / 农药 / 种子等"
              onChange={(value) =>
                onConfig({ agriCategory: value ? String(value) : "", agriVarieties: [] })
              }
            />
          </div>
          <div className={styles.fieldBlock}>
            <label>农资品种（可多选）</label>
            <Select
              mode="multiple"
              allowClear
              disabled={!config.agriCategory}
              value={config.agriVarieties}
              options={toOptions(AGRI_VARIETIES[config.agriCategory] ?? [])}
              placeholder={config.agriCategory ? "选择具体品种" : "请先选择农资类型"}
              onChange={(value) => onConfig({ agriVarieties: value as string[] })}
            />
          </div>
          <div className={`${styles.fieldBlock} ${styles.fieldWide}`}>
            <label>地区（可多选）</label>
            <Select
              mode="multiple"
              allowClear
              value={config.agriRegions}
              options={toOptions(ORIGINS)}
              placeholder="选择关注地区，可留空"
              onChange={(value) => onConfig({ agriRegions: value as string[] })}
            />
          </div>
        </div>
      )}

      {target === "policy" && (
        <div className={styles.formGrid}>
          <div className={styles.fieldBlock}>
            <label>政策层级 / 地区</label>
            <Select
              allowClear
              value={config.policyLevel || undefined}
              options={toOptions(POLICY_LEVELS)}
              placeholder="国家部委 / 广西 / 南宁 / 青秀区"
              onChange={(value) =>
                onConfig({ policyLevel: value ? String(value) : "" })
              }
            />
          </div>
          <div className={styles.fieldBlock}>
            <label>政策主题（可多选）</label>
            <Select
              mode="multiple"
              allowClear
              value={config.policyTopics}
              options={toOptions(POLICY_TOPICS)}
              placeholder="补贴 / 产业 / 环保等，可留空"
              onChange={(value) => onConfig({ policyTopics: value as string[] })}
            />
          </div>
        </div>
      )}

      {target === "news" && (
        <div className={styles.fieldBlock}>
          <label>资讯方向（可多选）</label>
          <Select
            mode="multiple"
            allowClear
            value={config.newsDirections}
            options={toOptions(NEWS_DIRECTIONS)}
            placeholder="种植技术 / 市场行情 / 科研成果等"
            onChange={(value) => onConfig({ newsDirections: value as string[] })}
          />
        </div>
      )}

      {target === "weather" && (
        <div className={styles.formGrid}>
          <div className={styles.fieldBlock}>
            <label>预警区县（可多选）</label>
            <Select
              mode="multiple"
              allowClear
              value={config.weatherDistricts}
              options={toOptions(WEATHER_DISTRICTS)}
              placeholder="选择南宁各区县"
              onChange={(value) => onConfig({ weatherDistricts: value as string[] })}
            />
          </div>
          <div className={styles.fieldBlock}>
            <label>预警类型（可多选）</label>
            <Select
              mode="multiple"
              allowClear
              value={config.weatherTypes}
              options={toOptions(WEATHER_TYPES)}
              placeholder="暴雨 / 高温 / 霜冻等，可留空"
              onChange={(value) => onConfig({ weatherTypes: value as string[] })}
            />
          </div>
        </div>
      )}

      <p className={styles.wizardNote}>
        这些字段会生成公共关键词，并作为采集器筛选与参数默认值的依据；具体采集方向仍可在参数步调整。
      </p>
    </div>
  );
}

/** 采集器多选：按目标过滤后的启用采集器。 */
export function CollectorStep({
  targetLabel,
  collectors,
  selected,
  onToggle,
}: {
  targetLabel: string;
  collectors: CollectorOut[];
  selected: string[];
  onToggle: (code: string) => void;
}) {
  return (
    <div className={styles.wizardSection}>
      <p className={styles.wizardNote}>
        当前目标「{targetLabel}」下共有 {collectors.length} 个可用采集器，可多选；
        每个采集器会生成一条子任务。
      </p>
      {collectors.length === 0 ? (
        <div className={styles.sourceEmpty}>该目标下暂无可选采集器，可切换为「全部采集器」。</div>
      ) : (
        <div className={styles.collectorPickGrid}>
          {collectors.map((collector) => {
            const active = selected.includes(collector.code);
            return (
              <button
                key={collector.code}
                type="button"
                className={`${styles.collectorPick} ${
                  active ? styles.collectorPickOn : ""
                }`}
                onClick={() => onToggle(collector.code)}
              >
                <span className={`${styles.pickCheck} ${active ? styles.pickCheckOn : ""}`}>
                  {active && <Check size={11} />}
                </span>
                <span className={styles.pickBody}>
                  <span className={styles.pickTitle}>{collector.name}</span>
                  <span className={styles.pickMeta}>
                    {collector.collector_type} · 风险 {collector.risk_level}
                    <br />
                    字段 {collector.available_fields.length} 个 · 最多{" "}
                    {collector.pacing.max_keywords} 个关键词
                  </span>
                </span>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

/** 预览/执行共用的任务摘要。 */
export function TaskSummary({
  name,
  mode,
  targetLabel,
  windowFrom,
  windowTo,
  intervalMinutes,
  retryCap,
  drafts,
  collectorMap,
  commonKeywords,
}: {
  name: string;
  mode: PlanMode;
  targetLabel: string;
  windowFrom: string;
  windowTo: string;
  intervalMinutes: number;
  retryCap: number;
  drafts: DraftSubtask[];
  collectorMap: Map<string, CollectorOut>;
  commonKeywords: string[];
}) {
  return (
    <div className={styles.wizardSection}>
      <div className={styles.previewCard}>
        <div className={styles.previewHead}>
          <b>{name}</b>
          <StatusPill tone={mode === "continuous" ? "primary" : "neutral"}>
            {mode === "continuous" ? "持续更新" : "周期补全"}
          </StatusPill>
          <span className={styles.pickMeta}>{targetLabel}</span>
        </div>
        <div className={styles.previewLine}>
          <span>
            执行窗口 <b>{windowFrom}–{windowTo}</b>
          </span>
          <span>
            间隔 <b>{mode === "continuous" ? `${intervalMinutes} 分钟` : "单次触发"}</b>
          </span>
          <span>
            重试上限 <b>{retryCap} 次</b>
          </span>
          <span>
            采集器 <b>{drafts.length} 个</b>
          </span>
        </div>
        <div className={styles.previewLine}>
          <span>
            公共关键词 <b>{commonKeywords.join("、") || "—"}</b>
          </span>
        </div>
      </div>
      {drafts.map((draft) => {
        const collector = collectorMap.get(draft.collector_code);
        if (!collector) return null;
        const keywords = mergeKeywords(commonKeywords, draft.keywords);
        return (
          <div key={draft.key} className={styles.previewCard}>
            <div className={styles.previewHead}>
              <b>{collector.name}</b>
              <StatusPill tone="neutral">{collector.collector_type}</StatusPill>
              <span className={styles.pickMeta}>{pacingText(collector)}</span>
            </div>
            <div className={styles.previewLine}>
              <span>
                关键词{" "}
                <b>
                  {keywords.length > 0 ? keywords.join("、") : "列表型（无需关键词）"}
                </b>
              </span>
              {draft.keywords.length > 0 && (
                <span>
                  追加 <b>{draft.keywords.join("、")}</b>
                </span>
              )}
              <span>
                字段 <b>{draft.fields.join("、")}</b>
              </span>
              <span>
                页数上限 <b>{draft.max_pages_per_keyword}</b>
              </span>
              <span>
                单日上限 <b>{draft.daily_item_cap}</b>
              </span>
            </div>
            <div className={styles.previewLine}>
              <span>
                参数{" "}
                <b>
                  {Object.entries(draft.params)
                    .map(([field, value]) => `${field}=${String(value)}`)
                    .join(" · ") || "默认参数"}
                </b>
              </span>
            </div>
          </div>
        );
      })}
    </div>
  );
}
