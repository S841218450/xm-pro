import { Button, Drawer, Steps } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import dayjs from "dayjs";
import { useMemo, useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";
import {
  createPlan,
  disablePlan,
  triggerPlan,
} from "@/features/insight/collect-plans/services";
import { isEmptyParam } from "@/features/insight/collect-plans/planFormHelpers";
import type {
  CollectorOut,
  PlanIn,
  PlanMode,
} from "@/features/insight/collect-plans/types";

import { ParamsStep } from "./SourceTaskParamsStep";
import { CollectorStep, TargetStep, TaskSummary } from "./SourceTaskParts";
import {
  createDraft,
  EMPTY_TARGET_CONFIG,
  mergeKeywords,
  STEP_TITLES,
  suggestedKeywords,
  TARGET_OPTIONS,
  validateTarget,
  type DraftSubtask,
  type TargetConfig,
} from "./sourceTaskMeta";
import styles from "./collect.module.scss";

interface SourceTaskDrawerProps {
  collectors: CollectorOut[];
  onClose: () => void;
  onDone: () => void;
}

/** 新建采集任务：目标 → 采集器 → 参数 → 预览 → 执行（真实走采集计划创建与触发）。 */
export function SourceTaskDrawer({ collectors, onClose, onDone }: SourceTaskDrawerProps) {
  const { message } = useArcoFeedback();
  const [step, setStep] = useState(0);
  const [name, setName] = useState(`手动采集 · ${dayjs().format("MM-DD HH:mm")}`);
  const [target, setTarget] = useState("produce_price");
  const [targetConfig, setTargetConfig] = useState<TargetConfig>({
    ...EMPTY_TARGET_CONFIG,
  });
  const [commonKeywords, setCommonKeywords] = useState<string[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [mode, setMode] = useState<PlanMode>("backfill");
  const [windowFrom, setWindowFrom] = useState("04:00");
  const [windowTo, setWindowTo] = useState("07:00");
  const [intervalMinutes, setIntervalMinutes] = useState(1440);
  const [retryCap, setRetryCap] = useState(3);
  const [drafts, setDrafts] = useState<DraftSubtask[]>([]);

  const collectorMap = useMemo(
    () => new Map(collectors.map((collector) => [collector.code, collector])),
    [collectors],
  );
  const targetOption = TARGET_OPTIONS.find((option) => option.value === target);
  const targetCollectors = useMemo(() => {
    if (!targetOption || targetOption.value === "all") return collectors;
    const codes = new Set(targetOption.codes);
    return collectors.filter((collector) => codes.has(collector.code));
  }, [collectors, targetOption]);

  const { runAsync: execute, loading: executing } = useRequest(
    async () => {
      const plan = await createPlan(buildPayload());
      let result;
      try {
        result = await triggerPlan(plan.id);
      } catch (error) {
        try {
          await disablePlan(plan.id);
        } catch {
          // 停用失败时保留原始触发错误，提示用户去计划页处理
        }
        throw new Error(
          `计划「${plan.name}」已创建，但触发失败：${
            error instanceof Error ? error.message : "未知错误"
          }；计划已尝试停用，请到采集计划页确认`,
        );
      }
      let stopFailed = false;
      if (mode === "backfill") {
        try {
          await disablePlan(plan.id);
        } catch {
          stopFailed = true;
        }
      }
      return { plan, result, stopFailed };
    },
    { manual: true },
  );

  function changeTarget(next: string) {
    setTarget(next);
    setTargetConfig({ ...EMPTY_TARGET_CONFIG });
    setCommonKeywords([]);
    setSelected([]);
    setDrafts([]);
  }

  function changeConfig(patch: Partial<TargetConfig>) {
    const next = { ...targetConfig, ...patch };
    setTargetConfig(next);
    setCommonKeywords(suggestedKeywords(target, next));
  }

  function toggleCollector(code: string) {
    setSelected((prev) =>
      prev.includes(code) ? prev.filter((item) => item !== code) : [...prev, code],
    );
  }

  function patchDraft(key: string, patch: Partial<DraftSubtask>) {
    setDrafts((prev) =>
      prev.map((draft) => (draft.key === key ? { ...draft, ...patch } : draft)),
    );
  }

  function draftsForSelection(codes: string[]): DraftSubtask[] {
    const result: DraftSubtask[] = [];
    for (const code of codes) {
      const existing = drafts.find((draft) => draft.collector_code === code);
      if (existing) {
        result.push(existing);
        continue;
      }
      const collector = collectorMap.get(code);
      if (collector) result.push(createDraft(collector));
    }
    return result;
  }

  function validateDrafts(): string | null {
    if (!/^\d{2}:\d{2}$/.test(windowFrom) || !/^\d{2}:\d{2}$/.test(windowTo)) {
      return "执行窗口格式应为 HH:mm";
    }
    if (windowTo <= windowFrom) return "执行窗口的结束时间需晚于开始时间";
    if (mode === "continuous" && intervalMinutes < 5) {
      return "持续跟进的最小执行间隔为 5 分钟";
    }
    for (const draft of drafts) {
      const collector = collectorMap.get(draft.collector_code);
      if (!collector) return `采集器 ${draft.collector_code} 当前不可用`;
      const keywords = mergeKeywords(commonKeywords, draft.keywords);
      if (collector.collector_type !== "http_list" && keywords.length === 0) {
        return `「${collector.name}」至少填一个关键词`;
      }
      if (keywords.length > collector.pacing.max_keywords) {
        return `「${collector.name}」最多 ${collector.pacing.max_keywords} 个关键词`;
      }
      if (draft.fields.length === 0) return `「${collector.name}」至少选择一个采集字段`;
      const missingFields = collector.required_fields.filter(
        (field) => !draft.fields.includes(field),
      );
      if (missingFields.length > 0) {
        return `「${collector.name}」缺少必需字段：${missingFields.join("、")}`;
      }
      const missingParams = (collector.params_schema.required ?? []).filter((field) =>
        isEmptyParam(draft.params[field]),
      );
      if (missingParams.length > 0) {
        return `「${collector.name}」必填参数未填：${missingParams.join("、")}`;
      }
    }
    return null;
  }

  function buildPayload(): PlanIn {
    return {
      name: name.trim(),
      mode,
      interval_seconds: Math.max(300, Math.round(intervalMinutes * 60)),
      retry_cap: retryCap,
      window_from: windowFrom,
      window_to: windowTo,
      skip_probability: 0,
      remark: "由采集器管理页创建",
      subtasks: drafts.map((draft) => ({
        collector_code: draft.collector_code,
        keywords: mergeKeywords(commonKeywords, draft.keywords),
        params: draft.params,
        fields: draft.fields,
        max_pages_per_keyword: draft.max_pages_per_keyword,
        daily_item_cap: draft.daily_item_cap,
      })),
    };
  }

  function goNext() {
    if (step === 0) {
      if (!name.trim()) {
        message.warning?.("请填写任务名称");
        return;
      }
      const invalidTarget = validateTarget(target, targetConfig);
      if (invalidTarget) {
        message.error?.(invalidTarget);
        return;
      }
      setStep(1);
      return;
    }
    if (step === 1) {
      if (selected.length === 0) {
        message.warning?.("至少选择一个采集器");
        return;
      }
      setDrafts(draftsForSelection(selected));
      setStep(2);
      return;
    }
    if (step === 2) {
      const invalid = validateDrafts();
      if (invalid) {
        message.error?.(invalid);
        return;
      }
      setStep(3);
      return;
    }
    setStep((prev) => Math.min(prev + 1, 4));
  }

  async function handleExecute() {
    try {
      const { plan, result, stopFailed } = await execute();
      if (result.run_ids.length === 0) {
        message.warning?.(`「${plan.name}」已创建，但采集器均在冷却中，本轮未入队`);
      } else {
        message.success?.(
          `「${plan.name}」已创建并触发 ${result.run_ids.length} 条采集任务`,
        );
      }
      if (stopFailed) {
        message.warning?.(
          "周期补全计划停用失败，请到采集计划页手动停用，避免重复调度",
        );
      }
      onDone();
      onClose();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "创建采集任务失败");
    }
  }

  const targetLabel = targetOption?.label ?? "全部";

  return (
    <Drawer
      visible
      width={780}
      title="新建采集任务"
      focusLock
      unmountOnExit
      footer={
        <div className={styles.wizardFooter}>
          <Button onClick={onClose}>取消</Button>
          <span className={styles.wizardSpacer} />
          {step > 0 && <Button onClick={() => setStep((prev) => prev - 1)}>上一步</Button>}
          {step < 4 ? (
            <Button type="primary" onClick={goNext}>
              下一步
            </Button>
          ) : (
            <Button type="primary" loading={executing} onClick={() => void handleExecute()}>
              创建并执行
            </Button>
          )}
        </div>
      }
      onCancel={onClose}
    >
      <Steps current={step} size="small" className={styles.wizardSteps}>
        {STEP_TITLES.map((title) => (
          <Steps.Step key={title} title={title} />
        ))}
      </Steps>

      {step === 0 && (
        <TargetStep
          name={name}
          onName={setName}
          target={target}
          onTarget={changeTarget}
          config={targetConfig}
          onConfig={changeConfig}
        />
      )}

      {step === 1 && (
        <CollectorStep
          targetLabel={targetLabel}
          collectors={targetCollectors}
          selected={selected}
          onToggle={toggleCollector}
        />
      )}

      {step === 2 && (
        <ParamsStep
          mode={mode}
          onMode={setMode}
          intervalMinutes={intervalMinutes}
          onInterval={setIntervalMinutes}
          windowFrom={windowFrom}
          onWindowFrom={setWindowFrom}
          windowTo={windowTo}
          onWindowTo={setWindowTo}
          retryCap={retryCap}
          onRetryCap={setRetryCap}
          commonKeywords={commonKeywords}
          onCommonKeywords={setCommonKeywords}
          drafts={drafts}
          collectorMap={collectorMap}
          onPatch={patchDraft}
        />
      )}

      {step === 3 && (
        <TaskSummary
          name={name}
          mode={mode}
          targetLabel={targetLabel}
          windowFrom={windowFrom}
          windowTo={windowTo}
          intervalMinutes={intervalMinutes}
          retryCap={retryCap}
          drafts={drafts}
          collectorMap={collectorMap}
          commonKeywords={commonKeywords}
        />
      )}

      {step === 4 && (
        <div className={styles.wizardSection}>
          <TaskSummary
            name={name}
            mode={mode}
            targetLabel={targetLabel}
            windowFrom={windowFrom}
            windowTo={windowTo}
            intervalMinutes={intervalMinutes}
            retryCap={retryCap}
            drafts={drafts}
            collectorMap={collectorMap}
            commonKeywords={commonKeywords}
          />
          <p className={styles.wizardNote}>
            {mode === "continuous"
              ? "点击创建并执行后，计划保持启用；本次立即执行一轮，后续由调度器按执行窗口与间隔继续运行。"
              : "点击创建并执行后，本次立即执行一轮，随后计划自动停用，避免重复调度。"}
          </p>
        </div>
      )}
    </Drawer>
  );
}
