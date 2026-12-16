import {
  Button,
  Drawer,
  Form,
  Input,
  InputNumber,
  Modal,
  Select,
  Space,
} from "@arco-design/web-react";
import dayjs from "dayjs";
import { Award, FlaskConical, Layers, Plus, Scale } from "lucide-react";
import { useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";
import { MetricCard, MetricGrid, PanelCard } from "@/components/ui";

import {
  HARVEST_GRADE_LABEL,
  PLOT_SELECT_OPTIONS,
  VARIETY_SELECT_OPTIONS,
  harvestBatches,
  type HarvestBatchItem,
  type HarvestGradeCode,
  type HarvestGradeItem,
} from "../mock";
import { formatKg, gradeWeight } from "../utils";
import { HarvestBatchCard } from "./HarvestBatchCard";
import styles from "./HarvestsPage.module.scss";

const GRADE_CODES: HarvestGradeCode[] = ["special", "first", "second", "reject"];

interface BatchFormValues {
  plot: string;
  variety: string;
  date: string;
  totalWeightKg: number;
  special: number;
  first: number;
  second: number;
  reject: number;
  remark?: string;
}

interface QualityFormValues {
  sugarContent?: number;
  appearance?: string;
  reportUrl?: string;
}

/** 生产经营 · 收获记录：批次卡片 + 分级称重条 + 质检（mock）。 */
export function HarvestsPage() {
  const { message } = useArcoFeedback();
  const [batches, setBatches] = useState<HarvestBatchItem[]>(harvestBatches);

  const [createOpen, setCreateOpen] = useState(false);
  const [qualityTarget, setQualityTarget] = useState<HarvestBatchItem | null>(null);
  const [batchForm] = Form.useForm<BatchFormValues>();
  const [qualityForm] = Form.useForm<QualityFormValues>();

  const totalKg = batches.reduce((sum, batch) => sum + batch.totalWeightKg, 0);
  const topKg = batches.reduce(
    (sum, batch) => sum + gradeWeight(batch, "special") + gradeWeight(batch, "first"),
    0,
  );
  const qualityCount = batches.filter((batch) => batch.quality).length;
  const topPercent = totalKg > 0 ? (topKg / totalKg) * 100 : 0;

  function openCreate() {
    batchForm.resetFields();
    batchForm.setFieldsValue({
      plot: PLOT_SELECT_OPTIONS[0]?.value,
      variety: VARIETY_SELECT_OPTIONS[0]?.value,
      date: dayjs().format("YYYY-MM-DD"),
      special: 0,
      first: 0,
      second: 0,
      reject: 0,
    });
    setCreateOpen(true);
  }

  async function submitBatch() {
    let values: BatchFormValues;
    try {
      values = await batchForm.validate();
    } catch {
      return;
    }
    const gradeWeights: Record<HarvestGradeCode, number> = {
      special: values.special ?? 0,
      first: values.first ?? 0,
      second: values.second ?? 0,
      reject: values.reject ?? 0,
    };
    const gradeSum = GRADE_CODES.reduce((sum, code) => sum + gradeWeights[code], 0);
    const diff = gradeSum - values.totalWeightKg;
    if (Math.abs(diff) > 0.001 && !values.remark?.trim()) {
      message.warning?.(
        `分级合计 ${formatKg(gradeSum)} kg 与总重 ${formatKg(values.totalWeightKg)} kg 不一致，请补备注说明差额（损耗/未称重）`,
      );
      return;
    }
    const grades: HarvestGradeItem[] = GRADE_CODES.filter((code) => gradeWeights[code] > 0).map(
      (code) => ({ grade: code, weightKg: gradeWeights[code] }),
    );
    const batch: HarvestBatchItem = {
      id: `h-${Date.now()}`,
      batchNo: `HB-${dayjs(values.date).format("MMDD")}-${String(batches.length + 1).padStart(2, "0")}`,
      plot: values.plot,
      variety: values.variety,
      date: values.date,
      totalWeightKg: values.totalWeightKg,
      grades,
      remark: values.remark?.trim() || undefined,
      status: "recorded",
    };
    setBatches((list) => [batch, ...list]);
    setCreateOpen(false);
    message.success?.("采收批次已登记（mock）");
  }

  function openQuality(batch: HarvestBatchItem) {
    qualityForm.resetFields();
    qualityForm.setFieldsValue({
      sugarContent: batch.quality?.sugarContent,
      appearance: batch.quality?.appearance ?? "",
      reportUrl: batch.quality?.reportUrl ?? "",
    });
    setQualityTarget(batch);
  }

  async function submitQuality() {
    if (!qualityTarget) return;
    let values: QualityFormValues;
    try {
      values = await qualityForm.validate();
    } catch {
      return;
    }
    const target = qualityTarget;
    const quality =
      values.sugarContent === undefined && !values.appearance?.trim() && !values.reportUrl?.trim()
        ? undefined
        : {
            sugarContent: values.sugarContent,
            appearance: values.appearance?.trim() || undefined,
            reportUrl: values.reportUrl?.trim() || undefined,
          };
    setBatches((list) =>
      list.map((batch) => (batch.id === target.id ? { ...batch, quality } : batch)),
    );
    setQualityTarget(null);
    message.success?.(`已登记「${target.batchNo}」质检结果（mock）`);
  }

  return (
    <div className={styles.page}>
      <MetricGrid>
        <MetricCard
          icon={<Layers size={20} />}
          label="采收批次"
          value={batches.length}
          unit="批"
          sub={`合计 ${formatKg(totalKg)} kg`}
          tone="green"
        />
        <MetricCard
          icon={<Scale size={20} />}
          label="累计采收"
          value={formatKg(totalKg)}
          unit="kg"
          sub={`特级 + 一级 ${formatKg(topKg)} kg`}
          tone="green"
        />
        <MetricCard
          icon={<Award size={20} />}
          label="特级 + 一级占比"
          value={topPercent.toFixed(1)}
          unit="%"
          sub="按重量口径，随批次实时计算"
          tone="amber"
        />
        <MetricCard
          icon={<FlaskConical size={20} />}
          label="质检覆盖"
          value={`${qualityCount} / ${batches.length}`}
          sub="糖度 · 外观 · 检测报告（选填）"
          tone="neutral"
        />
      </MetricGrid>

      <PanelCard
        title="采收批次"
        extra={
          <Button type="primary" size="small" icon={<Plus size={13} />} onClick={openCreate}>
            新建批次
          </Button>
        }
      >
        <div className={styles.batchGrid}>
          {batches.map((batch) => (
            <HarvestBatchCard key={batch.id} batch={batch} onQuality={openQuality} />
          ))}
        </div>
        <div className={styles.sumRow}>
          <span className={styles.hint}>
            分级合计须等于批次总重；差额须在备注说明（损耗 / 未称重）。不联动库存。
          </span>
          <span className={styles.total}>
            合计 <b>{formatKg(totalKg)}</b> kg · {batches.length} 批
          </span>
        </div>
      </PanelCard>

      {/* 新建采收批次 */}
      <Drawer
        title="新建采收批次"
        visible={createOpen}
        width={640}
        onCancel={() => setCreateOpen(false)}
        footer={
          <Space>
            <Button onClick={() => setCreateOpen(false)}>取消</Button>
            <Button type="primary" onClick={submitBatch}>保存</Button>
          </Space>
        }
      >
        <Form form={batchForm} layout="vertical">
          <div className={styles.formGrid}>
            <Form.Item label="地块" field="plot" rules={[{ required: true, message: "请选择地块" }]}>
              <Select options={PLOT_SELECT_OPTIONS} />
            </Form.Item>
            <Form.Item label="品种" field="variety" rules={[{ required: true, message: "请选择品种" }]}>
              <Select options={VARIETY_SELECT_OPTIONS} />
            </Form.Item>
            <Form.Item label="采收日期" field="date" rules={[{ required: true, message: "请填写采收日期" }]}>
              <Input placeholder="YYYY-MM-DD" maxLength={16} />
            </Form.Item>
            <Form.Item label="批次总重（kg）" field="totalWeightKg" rules={[{ required: true, message: "请填写总重" }]}>
              <InputNumber min={0.001} precision={3} />
            </Form.Item>
          </div>

          <div className={styles.gradeFormRow}>
            {GRADE_CODES.map((code) => (
              <Form.Item
                key={code}
                label={`${HARVEST_GRADE_LABEL[code]}（kg）`}
                field={code}
                rules={[{ required: true, message: "填写重量" }]}
              >
                <InputNumber min={0} precision={3} />
              </Form.Item>
            ))}
          </div>

          <Form.Item label="备注（分级合计与总重不一致时必填）" field="remark">
            <Input.TextArea placeholder="如：次果 70kg 未单独称重，损耗计入备注" maxLength={200} rows={3} />
          </Form.Item>
        </Form>
      </Drawer>

      {/* 登记质检 */}
      <Modal
        title={`登记质检 · ${qualityTarget?.batchNo ?? ""}`}
        visible={!!qualityTarget}
        onCancel={() => setQualityTarget(null)}
        onOk={() => void submitQuality()}
        okText="保存"
      >
        <Form form={qualityForm} layout="vertical">
          <Form.Item label="糖度（°Bx）" field="sugarContent">
            <InputNumber min={0} max={30} precision={1} />
          </Form.Item>
          <Form.Item label="外观" field="appearance">
            <Input placeholder="如：着色均匀 / 果面洁净" maxLength={64} />
          </Form.Item>
          <Form.Item label="检测报告链接（可选）" field="reportUrl">
            <Input placeholder="如：oss://reports/hb-1203-01.pdf" maxLength={200} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
