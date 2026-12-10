import {
  Button,
  Checkbox,
  Drawer,
  Form,
  Input,
  InputNumber,
  InputTag,
  Radio,
  Select,
  Tag,
  TimePicker,
} from "@arco-design/web-react";
import { useRequest } from "ahooks";
import { Trash2 } from "lucide-react";
import { useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";

import styles from "./CollectPlansPage.module.scss";
import type {
  CollectorOut,
  CollectorParams,
  JsonSchemaProperty,
  ParamValue,
  PlanDetailOut,
  PlanIn,
  PlanMode,
} from "./types";

/** 前端子任务草稿：编辑期只存表单值，提交时才拼成 SubTaskIn。 */
interface SubTaskDraft {
  key: string;
  collector_code: string;
  keywords: string[];
  params: CollectorParams;
  fields: string[];
  max_pages_per_keyword: number;
}

interface PlanBaseValues {
  name: string;
  mode: PlanMode;
  interval_minutes: number;
  retry_cap: number;
  window_from: string;
  window_to: string;
  skip_probability: number;
  remark: string;
}

interface PlanFormDrawerProps {
  visible: boolean;
  /** null = 新建；非空 = 编辑（含现有子任务）。 */
  plan: PlanDetailOut | null;
  collectors: CollectorOut[];
  collectorsLoading: boolean;
  onClose: () => void;
  onSubmit: (payload: PlanIn) => Promise<void>;
}

const MODE_OPTIONS: { label: string; value: PlanMode }[] = [
  { label: "持续跟进", value: "continuous" },
  { label: "周期补全", value: "backfill" },
];

const RISK_COLOR: Record<string, string> = {
  low: "green",
  medium: "orange",
  high: "red",
};

let draftSeq = 0;

function nextDraftKey(): string {
  draftSeq += 1;
  return `subtask-${draftSeq}`;
}

function isPlanMode(value: string): value is PlanMode {
  return value === "continuous" || value === "backfill";
}

/** 按 JSON Schema 的 type 把一个任意值收敛成控件可用的参数值。 */
function coerceParam(prop: JsonSchemaProperty, raw: unknown): ParamValue {
  if (prop.type === "array") {
    return Array.isArray(raw) ? raw.filter((item): item is string => typeof item === "string") : [];
  }
  if (prop.type === "integer" || prop.type === "number") {
    if (typeof raw === "number") return raw;
    const parsed = Number(raw);
    return Number.isFinite(parsed) ? parsed : (prop.minimum ?? 0);
  }
  if (typeof raw === "string") return raw;
  if (raw === undefined || raw === null) return "";
  return String(raw);
}

/** 采集器默认参数：优先 default_params，其次 schema 里的 default。 */
function defaultParamsOf(collector: CollectorOut): CollectorParams {
  const properties = collector.params_schema.properties ?? {};
  const params: CollectorParams = {};
  Object.entries(properties).forEach(([name, prop]) => {
    const fallback = name in collector.default_params ? collector.default_params[name] : prop.default;
    params[name] = coerceParam(prop, fallback);
  });
  return params;
}

/** 回填已有子任务参数（按当前能力清单的 schema 校正类型）。 */
function paramsOfCollector(
  collector: CollectorOut | undefined,
  raw: Record<string, unknown>,
): CollectorParams {
  if (!collector) {
    const params: CollectorParams = {};
    Object.entries(raw).forEach(([name, value]) => {
      if (typeof value === "string" || typeof value === "number") {
        params[name] = value;
      } else if (Array.isArray(value)) {
        params[name] = value.filter((item): item is string => typeof item === "string");
      }
    });
    return params;
  }
  const properties = collector.params_schema.properties ?? {};
  const params: CollectorParams = {};
  Object.entries(properties).forEach(([name, prop]) => {
    const value = name in raw ? raw[name] : prop.default;
    params[name] = coerceParam(prop, value);
  });
  return params;
}

function draftsFromPlan(plan: PlanDetailOut | null, collectors: CollectorOut[]): SubTaskDraft[] {
  if (!plan) return [];
  const byCode = new Map(collectors.map((collector) => [collector.code, collector]));
  return plan.subtasks.map((subtask) => {
    const collector = byCode.get(subtask.collector_code);
    return {
      key: nextDraftKey(),
      collector_code: subtask.collector_code,
      keywords: subtask.keywords,
      params: paramsOfCollector(collector, subtask.params),
      fields: subtask.fields,
      max_pages_per_keyword: subtask.max_pages_per_keyword || 10,
    };
  });
}

function baseValuesOf(plan: PlanDetailOut | null): PlanBaseValues {
  if (!plan) {
    return {
      name: "",
      mode: "continuous",
      interval_minutes: 1440,
      retry_cap: 3,
      window_from: "04:00",
      window_to: "07:00",
      skip_probability: 0,
      remark: "",
    };
  }
  return {
    name: plan.name,
    mode: isPlanMode(plan.mode) ? plan.mode : "continuous",
    interval_minutes: Math.max(5, Math.round(plan.interval_seconds / 60)),
    retry_cap: plan.retry_cap,
    window_from: plan.window_from,
    window_to: plan.window_to,
    skip_probability: plan.skip_probability,
    remark: plan.remark ?? "",
  };
}

/** 风险档与礼貌参数，只读展示（用户只能更保守，不能更激进）。 */
function pacingText(collector: CollectorOut): string {
  const pacing = collector.pacing;
  const runs = pacing.daily_runs > 0 ? `每日 ${pacing.daily_runs} 次` : "每日不限次";
  const items = pacing.daily_items > 0 ? `每日 ${pacing.daily_items} 条` : "每日不限量";
  return [
    collector.risk_level,
    `关键词间隔 ${pacing.key_pause_min_seconds}–${pacing.key_pause_max_seconds}s`,
    `页面间隔 ${pacing.page_pause_min_seconds}–${pacing.page_pause_max_seconds}s`,
    runs,
    items,
    `最多 ${pacing.max_keywords} 个关键词`,
  ].join(" · ");
}

function isEmptyParam(value: ParamValue | undefined): boolean {
  if (value === undefined) return true;
  if (Array.isArray(value)) return value.length === 0;
  if (typeof value === "string") return value.trim() === "";
  return false;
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

  function renderParam(draft: SubTaskDraft, name: string, prop: JsonSchemaProperty) {
    const value = draft.params[name];
    if (prop.type === "array") {
      return (
        <InputTag
          value={Array.isArray(value) ? value : []}
          placeholder={prop.description ?? "输入后回车添加"}
          onChange={(next: string[]) => changeParam(draft, name, next)}
        />
      );
    }
    if (prop.type === "integer" || prop.type === "number") {
      return (
        <InputNumber
          value={typeof value === "number" ? value : undefined}
          min={prop.minimum}
          max={prop.maximum}
          precision={prop.type === "integer" ? 0 : undefined}
          placeholder={prop.description ?? "请输入"}
          style={{ width: "100%" }}
          onChange={(next) => changeParam(draft, name, next)}
        />
      );
    }
    return (
      <Input
        value={typeof value === "string" ? value : ""}
        placeholder={prop.description ?? "请输入"}
        onChange={(next) => changeParam(draft, name, next)}
      />
    );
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
          <section className={styles.section}>
            <div className={styles.section__title}>基本信息</div>
            <Form.Item
              field="name"
              label="计划名称"
              rules={[
                { required: true, message: "请输入计划名称" },
                {
                  validator: (value, callback) => {
                    if (typeof value === "string" && value.trim() !== "") {
                      callback();
                      return;
                    }
                    if (value !== undefined) callback("计划名称不能为空");
                  },
                },
              ]}
            >
              <Input placeholder="如：政务站群政策周巡检" maxLength={64} showWordLimit />
            </Form.Item>
            <div className={styles.row}>
              <Form.Item
                field="mode"
                label="模式"
                className={styles.col}
                rules={[{ required: true, message: "请选择模式" }]}
              >
                <Radio.Group>
                  {MODE_OPTIONS.map((option) => (
                    <Radio key={option.value} value={option.value}>
                      {option.label}
                    </Radio>
                  ))}
                </Radio.Group>
              </Form.Item>
              <Form.Item field="interval_minutes" label="执行间隔（分钟）" className={styles.col}>
                <InputNumber min={5} max={10080} step={5} precision={0} style={{ width: "100%" }} />
              </Form.Item>
            </div>
            <div className={styles.row}>
              <Form.Item
                field="window_from"
                label="窗口开始（HH:MM）"
                className={styles.col}
                rules={[{ required: true, message: "请选择开始时间" }]}
              >
                <TimePicker format="HH:mm" disableConfirm style={{ width: "100%" }} />
              </Form.Item>
              <Form.Item
                field="window_to"
                label="窗口结束（HH:MM）"
                className={styles.col}
                rules={[{ required: true, message: "请选择结束时间" }]}
              >
                <TimePicker format="HH:mm" disableConfirm style={{ width: "100%" }} />
              </Form.Item>
            </div>
            <div className={styles.row}>
              <Form.Item field="skip_probability" label="跳过概率（%）" className={styles.col}>
                <InputNumber min={0} max={100} precision={0} style={{ width: "100%" }} />
              </Form.Item>
              <Form.Item field="retry_cap" label="重试上限" className={styles.col}>
                <InputNumber min={1} max={10} precision={0} style={{ width: "100%" }} />
              </Form.Item>
            </div>
            <Form.Item field="remark" label="备注">
              <Input.TextArea placeholder="用途说明（可选）" maxLength={255} showWordLimit autoSize />
            </Form.Item>
          </section>

          <section className={styles.section}>
            <div className={styles.section__title}>
              子任务
              <span className={styles.section__extra}>
                <Select
                  key={drafts.length}
                  placeholder="选择采集器添加"
                  value={undefined}
                  disabled={collectorsLoading}
                  style={{ width: 240 }}
                  options={addable.map((collector) => ({
                    label: `${collector.name}（${collector.risk_level}）`,
                    value: collector.code,
                  }))}
                  onChange={(code: string) => addSubtask(code)}
                />
              </span>
            </div>
            {collectorsLoading && <div className={styles.hint}>采集器能力加载中…</div>}
            {!collectorsLoading && addable.length === 0 && (
              <div className={styles.hint}>可用采集器已全部添加，保存后可继续新增计划</div>
            )}
            {drafts.length === 0 && (
              <div className={styles.subtask__empty}>还没有子任务，先选择采集器</div>
            )}
            {drafts.map((draft) => {
              const collector = collectorMap.get(draft.collector_code);
              const requiredParams = collector?.params_schema.required ?? [];
              const properties = Object.entries(collector?.params_schema.properties ?? {});
              return (
                <div className={styles.subtask} key={draft.key}>
                  <div className={styles.subtask__head}>
                    <span className={styles.subtask__title}>
                      {collector?.name ?? `${draft.collector_code}（不可用）`}
                    </span>
                    {collector && (
                      <>
                        <Tag size="small">{collector.collector_type}</Tag>
                        <Tag size="small" color={RISK_COLOR[collector.risk_level] ?? "gray"}>
                          {collector.risk_level}
                        </Tag>
                      </>
                    )}
                    <span className={styles.subtask__push} />
                    <Button
                      size="mini"
                      type="text"
                      status="danger"
                      icon={<Trash2 size={14} />}
                      onClick={() => removeSubtask(draft.key)}
                    >
                      移除
                    </Button>
                  </div>

                  <div className={styles.subtask__pacing}>
                    {collector
                      ? pacingText(collector)
                      : "该采集器已停用或不在能力清单中，保存时由后端校验"}
                  </div>
                  {collector?.notes && <div className={styles.subtask__notes}>{collector.notes}</div>}

                  {collector && (
                    <>
                      <div className={styles.subtask__field}>
                        <div className={styles.subtask__label}>关键词</div>
                        <div className={styles.subtask__control}>
                          <InputTag
                            value={draft.keywords}
                            placeholder="输入关键词后回车，最多按采集器限额"
                            onChange={(next: string[]) =>
                              changeKeywords(draft, collector.pacing.max_keywords, next)
                            }
                          />
                          <div className={styles.hint}>
                            最多 {collector.pacing.max_keywords} 个（当前 {draft.keywords.length} 个）
                          </div>
                        </div>
                      </div>

                      {properties.map(([name, prop]) => (
                        <div className={styles.subtask__field} key={`${draft.key}-${name}`}>
                          <div className={styles.subtask__label}>
                            {prop.title ?? name}
                            {requiredParams.includes(name) && (
                              <span className={styles.required}>*</span>
                            )}
                          </div>
                          <div className={styles.subtask__control}>
                            {renderParam(draft, name, prop)}
                            {prop.description && (
                              <div className={styles.hint}>{prop.description}</div>
                            )}
                          </div>
                        </div>
                      ))}

                      <div className={styles.subtask__field}>
                        <div className={styles.subtask__label}>采集字段</div>
                        <div className={styles.subtask__control}>
                          <Checkbox.Group
                            value={draft.fields}
                            onChange={(next: string[]) => changeFields(draft, collector, next)}
                            options={collector.available_fields.map((field) => ({
                              label: field,
                              value: field,
                              disabled: collector.required_fields.includes(field),
                            }))}
                          />
                          <div className={styles.hint}>
                            必选字段已锁定：{collector.required_fields.join("、")}
                          </div>
                        </div>
                      </div>

                      <div className={styles.subtask__field}>
                        <div className={styles.subtask__label}>单关键词最大页数</div>
                        <div className={styles.subtask__control}>
                          <InputNumber
                            min={1}
                            max={50}
                            precision={0}
                            value={draft.max_pages_per_keyword}
                            style={{ width: 140 }}
                            onChange={(next) =>
                              patchDraft(draft.key, { max_pages_per_keyword: next })
                            }
                          />
                        </div>
                      </div>
                    </>
                  )}
                </div>
              );
            })}
          </section>
        </div>
      </Form>
    </Drawer>
  );
}
