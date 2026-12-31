import {
  Checkbox,
  Input,
  InputNumber,
  InputTag,
  Radio,
  TimePicker,
} from "@arco-design/web-react";

import { useArcoFeedback } from "@/components/arco-feedback";
import { StatusPill } from "@/components/ui";
import { MODE_OPTIONS, pacingText } from "@/features/insight/collect-plans/planFormHelpers";
import type {
  CollectorOut,
  JsonSchemaProperty,
  ParamValue,
  PlanMode,
} from "@/features/insight/collect-plans/types";

import type { DraftSubtask } from "./sourceTaskMeta";
import { mergeKeywords } from "./sourceTaskMeta";
import styles from "./collect.module.scss";

function ParamControl({
  prop,
  value,
  onChange,
}: {
  prop: JsonSchemaProperty;
  value: ParamValue | undefined;
  onChange: (value: ParamValue) => void;
}) {
  if (prop.type === "array") {
    return (
      <InputTag
        value={Array.isArray(value) ? value : []}
        placeholder="输入后回车，可多个"
        onChange={(next) => onChange(next)}
      />
    );
  }
  if (prop.type === "integer" || prop.type === "number") {
    return (
      <InputNumber
        value={typeof value === "number" ? value : undefined}
        min={prop.minimum}
        max={prop.maximum}
        onChange={(next) => onChange(typeof next === "number" ? next : 0)}
      />
    );
  }
  return (
    <Input
      value={typeof value === "string" ? value : ""}
      placeholder={prop.description ?? ""}
      onChange={(next) => onChange(next)}
    />
  );
}

interface ParamsStepProps {
  mode: PlanMode;
  onMode: (value: PlanMode) => void;
  intervalMinutes: number;
  onInterval: (value: number) => void;
  windowFrom: string;
  onWindowFrom: (value: string) => void;
  windowTo: string;
  onWindowTo: (value: string) => void;
  retryCap: number;
  onRetryCap: (value: number) => void;
  commonKeywords: string[];
  onCommonKeywords: (value: string[]) => void;
  drafts: DraftSubtask[];
  collectorMap: Map<string, CollectorOut>;
  onPatch: (key: string, patch: Partial<DraftSubtask>) => void;
}

/** 参数调整：计划级执行模式/窗口 + 公共关键词 + 每个采集器的关键词追加、字段、页数与采集上限。 */
export function ParamsStep({
  mode,
  onMode,
  intervalMinutes,
  onInterval,
  windowFrom,
  onWindowFrom,
  windowTo,
  onWindowTo,
  retryCap,
  onRetryCap,
  commonKeywords,
  onCommonKeywords,
  drafts,
  collectorMap,
  onPatch,
}: ParamsStepProps) {
  const { message } = useArcoFeedback();

  function changeKeywords(draft: DraftSubtask, limit: number, next: string[]) {
    const effective = mergeKeywords(commonKeywords, next);
    if (effective.length > limit) {
      message.warning?.(`该采集器最多 ${limit} 个关键词（当前 ${effective.length} 个）`);
      return;
    }
    onPatch(draft.key, { keywords: next });
  }

  function changeFields(draft: DraftSubtask, collector: CollectorOut, next: string[]) {
    const selectedSet = new Set([...collector.required_fields, ...next]);
    onPatch(draft.key, {
      fields: collector.available_fields.filter((field) => selectedSet.has(field)),
    });
  }

  function changeParam(draft: DraftSubtask, field: string, value: ParamValue) {
    onPatch(draft.key, { params: { ...draft.params, [field]: value } });
  }

  return (
    <div className={styles.wizardSection}>
      <div className={styles.formGrid}>
        <div className={styles.fieldBlock}>
          <label>执行模式</label>
          <Radio.Group
            type="button"
            value={mode}
            options={MODE_OPTIONS}
            onChange={(value) => onMode(value as PlanMode)}
          />
        </div>
        {mode === "continuous" && (
          <div className={styles.fieldBlock}>
            <label>执行间隔（分钟）</label>
            <InputNumber
              value={intervalMinutes}
              min={5}
              max={10080}
              onChange={(value) => onInterval(typeof value === "number" ? value : 1440)}
            />
          </div>
        )}
        <div className={styles.fieldBlock}>
          <label>执行窗口（本地时间）</label>
          <div className={styles.windowRow}>
            <TimePicker
              format="HH:mm"
              value={windowFrom}
              onChange={(value) => onWindowFrom(value)}
            />
            <span>至</span>
            <TimePicker
              format="HH:mm"
              value={windowTo}
              onChange={(value) => onWindowTo(value)}
            />
          </div>
        </div>
        <div className={styles.fieldBlock}>
          <label>重试上限</label>
          <InputNumber
            value={retryCap}
            min={1}
            max={5}
            onChange={(value) => onRetryCap(typeof value === "number" ? value : 3)}
          />
        </div>
      </div>
      <div className={styles.paramCard}>
        <div className={styles.paramCardHead}>
          <b>公共关键词</b>
          <span className={styles.pickMeta}>
            应用到所有选中采集器；由采集目标自动生成，可增删
          </span>
        </div>
        <InputTag
          value={commonKeywords}
          placeholder="输入后回车，可多个"
          onChange={onCommonKeywords}
        />
      </div>
      <p className={styles.wizardNote}>
        内容时间范围由采集器水位增量决定，暂不支持按日期回溯；执行窗口只约束调度时段。
        列表型采集器可留空关键词，搜索型采集器至少需要一个关键词。
      </p>

      {drafts.map((draft) => {
        const collector = collectorMap.get(draft.collector_code);
        if (!collector) return null;
        const properties = collector.params_schema.properties ?? {};
        return (
          <div key={draft.key} className={styles.paramCard}>
            <div className={styles.paramCardHead}>
              <b>{collector.name}</b>
              <StatusPill tone="neutral">{collector.collector_type}</StatusPill>
              <span className={styles.pickMeta}>{pacingText(collector)}</span>
            </div>
            {(draft.note || draft.manualHint) && (
              <p className={styles.wizardNote}>
                {[draft.note, draft.manualHint].filter(Boolean).join(" ")}
              </p>
            )}
            <div className={styles.formGrid}>
              <div className={styles.fieldBlock}>
                <label>追加关键词（可选，最多 {collector.pacing.max_keywords} 个）</label>
                <InputTag
                  value={draft.keywords}
                  placeholder={
                    collector.collector_type === "http_list"
                      ? "公共词之外可留空"
                      : "公共词之外追加，合并后计入上限"
                  }
                  onChange={(value) =>
                    changeKeywords(draft, collector.pacing.max_keywords, value)
                  }
                />
              </div>
              <div className={styles.fieldBlock}>
                <label>单关键词页数上限</label>
                <InputNumber
                  value={draft.max_pages_per_keyword}
                  min={1}
                  max={50}
                  onChange={(value) =>
                    onPatch(draft.key, {
                      max_pages_per_keyword: typeof value === "number" ? value : 1,
                    })
                  }
                />
              </div>
              <div className={styles.fieldBlock}>
                <label>单日采集上限</label>
                <InputNumber
                  value={draft.daily_item_cap}
                  min={1}
                  max={10000}
                  onChange={(value) =>
                    onPatch(draft.key, {
                      daily_item_cap: typeof value === "number" ? value : 200,
                    })
                  }
                />
              </div>
              <div className={`${styles.fieldBlock} ${styles.fieldWide}`}>
                <label>采集字段（信息数据类型）</label>
                <Checkbox.Group
                  value={draft.fields}
                  onChange={(value) => changeFields(draft, collector, value as string[])}
                >
                  {collector.available_fields.map((field) => (
                    <Checkbox
                      key={field}
                      value={field}
                      disabled={collector.required_fields.includes(field)}
                    >
                      {field}
                    </Checkbox>
                  ))}
                </Checkbox.Group>
              </div>
            </div>
            {Object.keys(properties).length > 0 && (
              <div className={styles.formGrid}>
                {Object.entries(properties).map(([field, prop]) => (
                  <div key={field} className={styles.fieldBlock}>
                    <label
                      title={collector.param_ui?.[field]?.description ?? prop.description ?? ""}
                    >
                      {collector.param_ui?.[field]?.label ?? prop.title ?? field}
                      {(collector.params_schema.required ?? []).includes(field) ? " *" : ""}
                    </label>
                    <ParamControl
                      prop={prop}
                      value={draft.params[field]}
                      onChange={(value) => changeParam(draft, field, value)}
                    />
                  </div>
                ))}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
