import { Drawer, Form } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import { useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";

import styles from "./CollectPlansPage.module.scss";
import { PlanBasicSection, PlanSubtaskSection } from "./PlanFormSections";
import {
  baseValuesOf,
  defaultParamsOf,
  draftsFromPlan,
  isEmptyParam,
  nextDraftKey,
  type PlanBaseValues,
  type SubTaskDraft,
} from "./planFormHelpers";
import type { CollectorOut, ParamValue, PlanDetailOut, PlanIn } from "./types";

interface PlanFormDrawerProps {
  visible: boolean;
  /** null = 新建；非空 = 编辑（含现有子任务）。 */
  plan: PlanDetailOut | null;
  collectors: CollectorOut[];
  collectorsLoading: boolean;
  onClose: () => void;
  onSubmit: (payload: PlanIn) => Promise<void>;
}

/** 新建/编辑采集计划抽屉：基本信息 + 动态子任务表单（按采集器能力渲染）。 */
export function PlanFormDrawer({
  visible,
  plan,
  collectors,
  collectorsLoading,
  onClose,
  onSubmit,
}: PlanFormDrawerProps) {
  const { message } = useArcoFeedback();
  const [form] = Form.useForm<PlanBaseValues>();
  const [drafts, setDrafts] = useState<SubTaskDraft[]>(() => draftsFromPlan(plan, collectors));
  const { runAsync: submit, loading: submitting } = useRequest(
    (payload: PlanIn) => onSubmit(payload),
    { manual: true },
  );

  const collectorMap = new Map(collectors.map((collector) => [collector.code, collector]));
  const usedCodes = new Set(drafts.map((draft) => draft.collector_code));
  const addable = collectors.filter((collector) => collector.enabled && !usedCodes.has(collector.code));

  function patchDraft(key: string, patch: Partial<SubTaskDraft>) {
    setDrafts((prev) => prev.map((draft) => (draft.key === key ? { ...draft, ...patch } : draft)));
  }

  function addSubtask(code: string) {
    const collector = collectorMap.get(code);
    if (!collector) return;
    setDrafts((prev) => [
      ...prev,
      {
        key: nextDraftKey(),
        collector_code: collector.code,
        keywords: [],
        params: defaultParamsOf(collector),
        fields: [...collector.required_fields],
        max_pages_per_keyword: 10,
      },
    ]);
  }

  function removeSubtask(key: string) {
    setDrafts((prev) => prev.filter((draft) => draft.key !== key));
  }

  function changeKeywords(draft: SubTaskDraft, limit: number, next: string[]) {
    if (next.length > limit) {
      message.warning?.(`该采集器最多 ${limit} 个关键词（当前 ${next.length} 个）`);
      return;
    }
    patchDraft(draft.key, { keywords: next });
  }

  function changeFields(draft: SubTaskDraft, collector: CollectorOut, next: string[]) {
    const selected = new Set([...collector.required_fields, ...next]);
    patchDraft(draft.key, {
      fields: collector.available_fields.filter((field) => selected.has(field)),
    });
  }

  function changeParam(draft: SubTaskDraft, name: string, value: ParamValue) {
    patchDraft(draft.key, { params: { ...draft.params, [name]: value } });
  }

  function validateDrafts(): string | null {
    if (drafts.length === 0) return "至少添加一个子任务";
    for (const draft of drafts) {
      const collector = collectorMap.get(draft.collector_code);
      if (!collector) {
        return `采集器 ${draft.collector_code} 当前不可用，请移除该子任务后重试`;
      }
      if (draft.keywords.length === 0) return `「${collector.name}」至少填一个关键词`;
      if (draft.keywords.length > collector.pacing.max_keywords) {
        return `「${collector.name}」最多 ${collector.pacing.max_keywords} 个关键词`;
      }
      const missingFields = collector.required_fields.filter(
        (field) => !draft.fields.includes(field),
      );
      if (missingFields.length > 0) {
        return `「${collector.name}」缺少必需字段：${missingFields.join("、")}`;
      }
      const missingParams = (collector.params_schema.required ?? []).filter((name) =>
        isEmptyParam(draft.params[name]),
      );
      if (missingParams.length > 0) {
        return `「${collector.name}」必填参数未填：${missingParams.join("、")}`;
      }
    }
    return null;
  }

  function buildPayload(values: PlanBaseValues): PlanIn {
    const remark = (values.remark ?? "").trim();
    return {
      name: values.name.trim(),
      mode: values.mode,
      interval_seconds: Math.max(300, Math.round(values.interval_minutes * 60)),
      retry_cap: values.retry_cap,
      window_from: values.window_from,
      window_to: values.window_to,
      skip_probability: values.skip_probability,
      remark: remark === "" ? undefined : remark,
      subtasks: drafts.map((draft) => ({
        collector_code: draft.collector_code,
        keywords: draft.keywords,
        params: draft.params,
        fields: draft.fields,
        max_pages_per_keyword: draft.max_pages_per_keyword,
      })),
    };
  }

  async function handleOk() {
    let values: PlanBaseValues;
    try {
      values = await form.validate();
    } catch {
      return;
    }
    const invalid = validateDrafts();
    if (invalid) {
      message.error?.(invalid);
      return;
    }
    await submit(buildPayload(values)).catch(() => undefined);
  }

  return (
    <Drawer
      visible={visible}
      title={plan ? `编辑采集计划 · ${plan.name}` : "新建采集计划"}
      width={720}
      okText="保存"
      cancelText="取消"
      confirmLoading={submitting}
      unmountOnExit
      focusLock
      onOk={handleOk}
      onCancel={onClose}
    >
      <Form form={form} layout="vertical" initialValues={baseValuesOf(plan)}>
        <div className={styles.form}>
          <PlanBasicSection />
          <PlanSubtaskSection
            drafts={drafts}
            collectorMap={collectorMap}
            addable={addable}
            collectorsLoading={collectorsLoading}
            onAdd={addSubtask}
            onRemove={removeSubtask}
            onKeywords={changeKeywords}
            onFields={changeFields}
            onParam={changeParam}
            onPatch={patchDraft}
          />
        </div>
      </Form>
    </Drawer>
  );
}
