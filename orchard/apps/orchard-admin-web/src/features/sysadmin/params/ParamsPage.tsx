import { Button, Card, InputNumber, Space } from "@arco-design/web-react";
import { Save } from "lucide-react";
import { useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";

import styles from "./ParamsPage.module.scss";

interface ParamState {
  priceWindowStart: number;
  priceWindowEnd: number;
  priceSkipRate: number;
  policyWindowStart: number;
  policyWindowEnd: number;
  relevanceThreshold: number;
}

const DEFAULTS: ParamState = {
  priceWindowStart: 4,
  priceWindowEnd: 7,
  priceSkipRate: 35,
  policyWindowStart: 7,
  policyWindowEnd: 9,
  relevanceThreshold: 6,
};

/** 系统管理 · 系统参数：采集调度窗口/跳过概率 + Agent 相关性阈值。mock 初始值。 */
export function ParamsPage() {
  const { message } = useArcoFeedback();
  const [params, setParams] = useState<ParamState>(DEFAULTS);

  function set<K extends keyof ParamState>(key: K, value: number | undefined) {
    if (value !== undefined) {
      setParams((prev) => ({ ...prev, [key]: value }));
    }
  }

  return (
    <div className={styles.page}>
      <Card title="采集调度">
        <div className={styles.group}>
          <div className={styles.row}>
            <span className={styles.label}>价格采集窗口（小时）</span>
            <Space size="small">
              <InputNumber size="small" min={0} max={23} value={params.priceWindowStart} onChange={(v) => set("priceWindowStart", v)} />
              <span className={styles.dash}>–</span>
              <InputNumber size="small" min={0} max={23} value={params.priceWindowEnd} onChange={(v) => set("priceWindowEnd", v)} />
            </Space>
          </div>
          <div className={styles.row}>
            <span className={styles.label}>价格采集随机跳过概率（%）</span>
            <InputNumber size="small" min={0} max={100} value={params.priceSkipRate} onChange={(v) => set("priceSkipRate", v)} />
          </div>
          <div className={styles.row}>
            <span className={styles.label}>政策采集窗口（小时）</span>
            <Space size="small">
              <InputNumber size="small" min={0} max={23} value={params.policyWindowStart} onChange={(v) => set("policyWindowStart", v)} />
              <span className={styles.dash}>–</span>
              <InputNumber size="small" min={0} max={23} value={params.policyWindowEnd} onChange={(v) => set("policyWindowEnd", v)} />
            </Space>
          </div>
        </div>
      </Card>

      <Card title="Agent 研判">
        <div className={styles.group}>
          <div className={styles.row}>
            <span className={styles.label}>相关性打分阈值（0–10，低于跳过）</span>
            <InputNumber size="small" min={0} max={10} value={params.relevanceThreshold} onChange={(v) => set("relevanceThreshold", v)} />
          </div>
        </div>
      </Card>

      <div className={styles.saveRow}>
        <Button type="primary" icon={<Save size={14} />} onClick={() => message.success?.("参数已保存（mock）")}>
          保存参数
        </Button>
        <span className={styles.saveHint}>参数存系统参数表；scheduler 读取后在窗口内随机时刻入队。</span>
      </div>
    </div>
  );
}
