import { Button, Drawer, Steps } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import dayjs from "dayjs";
import { useMemo, useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";
import {
  buildParamDraft,
  createPlan,
  disablePlan,
  listTargetKinds,
  triggerPlan,
} from "@/features/insight/collect-plans/services";
import type { CollectorOut, PlanMode } from "@/features/insight/collect-plans/types";

import { ParamsStep } from "./SourceTaskParamsStep";
import { ProbeButton } from "./SourceTaskProbe";
import { CollectorStep, TargetStep, TaskSummary } from "./SourceTaskParts";
import { buildPlanPayload, toCollectorParams, validateDrafts } from "./sourceTaskPayload";
import {
  ALL_TARGET,
  createDraft,
  EMPTY_TARGET_CONFIG,
  mergeKeywords,
  STEP_TITLES,
  suggestedKeywords,
  TARGET_KIND_DESCS,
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

/** 新建采集任务：目标 → 采集器 → 参数 → 预览（试采）→ 执行（真实走采集计划创建与触发）。 */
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
  const [draftsTarget, setDraftsTarget] = useState<string | null>(null);
  const [building, setBuilding] = useState(false);

  const { data: targetKinds } = useRequest(listTargetKinds);
  const targetOptions = useMemo(() => {
    const options = (targetKinds ?? []).map((kind) => ({
      value: kind.value,
      label: kind.label,
      desc: TARGET_KIND_DESCS[kind.value] ?? "",
    }));
    return [...options, { value: ALL_TARGET, label: "全部采集器", desc: "不按业务目标筛选" }];
  }, [targetKinds]);

  const collectorMap = useMemo(
    () => new Map(collectors.map((collector) => [collector.code, collector])),
    [collectors],
  );
  const targetOption = targetOptions.find((option) => option.value === target);
  const targetCollectors = useMemo(() => {
    if (target === ALL_TARGET) return collectors;
    return collectors.filter((collector) => collector.target_kind === target);
  }, [collectors, target]);

  const { runAsync: execute, loading: executing } = useRequest(
    async () => {
      const plan = await createPlan(buildPlanPayload(payloadInput()));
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
    setDraftsTarget(null);
  }

  function changeConfig(patch: Partial<TargetConfig>) {
    const next = { ...targetConfig, ...patch };
    setTargetConfig(next);
    setCommonKeywords(suggestedKeywords(target, next));
    setDraftsTarget(null);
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

  /** 进入参数步：按意图向后端换参数草稿（无构建器的采集器只换关键词，参数沿用默认）。 */
  async function enterParamsStep(codes: string[]) {
    if (draftsTarget === target && codes.every((code) => drafts.some((d) => d.collector_code === code))) {
      setDrafts(draftsForSelection(codes));
      setStep(2);
      return;
    }
    setBuilding(true);
    try {
      const intent = { ...targetConfig } as Record<string, unknown>;
      const built: DraftSubtask[] = [];
      for (const code of codes) {
        const collector = collectorMap.get(code);
        if (!collector) continue;
        const draft = createDraft(collector);
        try {
          const res = await buildParamDraft(code, intent);
          draft.params = { ...draft.params, ...toCollectorParams(res.params) };
          draft.keywords = res.keywords.filter((word) => !commonKeywords.includes(word));
          draft.note = res.note;
          draft.manualHint = res.manual_hint;
        } catch (error) {
          message.warning?.(
            `「${collector.name}」意图换参失败，已用默认参数：${
              error instanceof Error ? error.message : "未知错误"
            }`,
          );
        }
        built.push(draft);
      }
      setDrafts(built);
      setDraftsTarget(target);
      setStep(2);
    } finally {
      setBuilding(false);
    }
  }

  function payloadInput() {
    return {
      name,
      mode,
      intervalMinutes,
      retryCap,
      windowFrom,
      windowTo,
      target,
      targetConfig,
      drafts,
      commonKeywords,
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
      void enterParamsStep(selected);
      return;
    }
    if (step === 2) {
      const invalid = validateDrafts(drafts, collectorMap, payloadInput());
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

  const targetLabel = targetOption?.label ?? target;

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
            <Button type="primary" loading={building} onClick={goNext}>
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
          options={targetOptions}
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
        <>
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
          <div className={styles.wizardSection}>
            <p className={styles.wizardNote}>
              试采只抓第 1 页前 10 条、不落库，用来确认参数能抓回预期条目；「命中」指命中关键词白名单。
            </p>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              {drafts.map((draft) => {
                const collector = collectorMap.get(draft.collector_code);
                if (!collector) return null;
                return (
                  <ProbeButton
                    key={draft.key}
                    collector={collector}
                    params={draft.params}
                    keywords={mergeKeywords(commonKeywords, draft.keywords)}
                  />
                );
              })}
            </div>
          </div>
        </>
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
