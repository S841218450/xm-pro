import {
  Button,
  Checkbox,
  Form,
  Input,
  InputNumber,
  InputTag,
  Radio,
  Select,
  Tag,
  TimePicker,
} from "@arco-design/web-react";
import { Trash2 } from "lucide-react";

import styles from "./CollectPlansPage.module.scss";
import {
  MODE_OPTIONS,
  RISK_COLOR,
  pacingText,
  type SubTaskDraft,
} from "./planFormHelpers";
import type { CollectorOut, JsonSchemaProperty, ParamValue } from "./types";

/** 基本信息表单段：字段经 Form 上下文注册到父级 form 实例。 */
export function PlanBasicSection() {
  return (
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
  );
}

interface PlanSubtaskSectionProps {
  drafts: SubTaskDraft[];
  collectorMap: Map<string, CollectorOut>;
  addable: CollectorOut[];
  collectorsLoading: boolean;
  onAdd: (code: string) => void;
  onRemove: (key: string) => void;
  onKeywords: (draft: SubTaskDraft, limit: number, next: string[]) => void;
  onFields: (draft: SubTaskDraft, collector: CollectorOut, next: string[]) => void;
  onParam: (draft: SubTaskDraft, name: string, value: ParamValue) => void;
  onPatch: (key: string, patch: Partial<SubTaskDraft>) => void;
}

/** 子任务表单段：按采集器能力清单渲染每个子任务的参数/字段控件。 */
export function PlanSubtaskSection({
  drafts,
  collectorMap,
  addable,
  collectorsLoading,
  onAdd,
  onRemove,
  onKeywords,
  onFields,
  onParam,
  onPatch,
}: PlanSubtaskSectionProps) {
  return (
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
            onChange={(code: string) => onAdd(code)}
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
      {drafts.map((draft) => (
        <SubtaskCard
          key={draft.key}
          draft={draft}
          collector={collectorMap.get(draft.collector_code)}
          onKeywords={onKeywords}
          onFields={onFields}
          onParam={onParam}
          onPatch={onPatch}
          onRemove={onRemove}
        />
      ))}
    </section>
  );
}

interface SubtaskCardProps {
  draft: SubTaskDraft;
  collector: CollectorOut | undefined;
  onKeywords: (draft: SubTaskDraft, limit: number, next: string[]) => void;
  onFields: (draft: SubTaskDraft, collector: CollectorOut, next: string[]) => void;
  onParam: (draft: SubTaskDraft, name: string, value: ParamValue) => void;
  onPatch: (key: string, patch: Partial<SubTaskDraft>) => void;
  onRemove: (key: string) => void;
}

/** 按 JSON Schema type 渲染单个参数控件。 */
function renderParam(
  draft: SubTaskDraft,
  name: string,
  prop: JsonSchemaProperty,
  onParam: (draft: SubTaskDraft, name: string, value: ParamValue) => void,
) {
  const value = draft.params[name];
  if (prop.type === "array") {
    return (
      <InputTag
        value={Array.isArray(value) ? value : []}
        placeholder={prop.description ?? "输入后回车添加"}
        onChange={(next: string[]) => onParam(draft, name, next)}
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
        onChange={(next) => onParam(draft, name, next)}
      />
    );
  }
  return (
    <Input
      value={typeof value === "string" ? value : ""}
      placeholder={prop.description ?? "请输入"}
      onChange={(next) => onParam(draft, name, next)}
    />
  );
}

/** 单个子任务卡片：采集器名/风险档头部 + 关键词、动态参数与字段控件。 */
export function SubtaskCard({
  draft,
  collector,
  onKeywords,
  onFields,
  onParam,
  onPatch,
  onRemove,
}: SubtaskCardProps) {
  const requiredParams = collector?.params_schema.required ?? [];
  const properties = Object.entries(collector?.params_schema.properties ?? {});
  return (
    <div className={styles.subtask}>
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
          onClick={() => onRemove(draft.key)}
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
                  onKeywords(draft, collector.pacing.max_keywords, next)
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
                {collector?.param_ui?.[name]?.label ?? prop.title ?? name}
                {requiredParams.includes(name) && (
                  <span className={styles.required}>*</span>
                )}
              </div>
              <div className={styles.subtask__control}>
                {renderParam(draft, name, prop, onParam)}
                {(collector?.param_ui?.[name]?.description ?? prop.description) && (
                  <div className={styles.hint}>
                    {collector?.param_ui?.[name]?.description ?? prop.description}
                  </div>
                )}
              </div>
            </div>
          ))}

          <div className={styles.subtask__field}>
            <div className={styles.subtask__label}>采集字段</div>
            <div className={styles.subtask__control}>
              <Checkbox.Group
                value={draft.fields}
                onChange={(next: string[]) => onFields(draft, collector, next)}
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
                  onPatch(draft.key, { max_pages_per_keyword: next })
                }
              />
            </div>
          </div>
        </>
      )}
    </div>
  );
}
