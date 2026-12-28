import { Button, Drawer, Tag } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import { FlaskConical } from "lucide-react";
import { useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";
import { probeCollector } from "@/features/insight/collect-plans/services";
import type { CollectorOut, ProbeOut } from "@/features/insight/collect-plans/types";

import styles from "./collect.module.scss";

interface ProbeButtonProps {
  collector: CollectorOut;
  params: Record<string, unknown>;
  keywords: string[];
}

/** 试采一页：限 10 条、不落库；被拒（冷却/开关）由后端业务码带出原因。 */
export function ProbeButton({ collector, params, keywords }: ProbeButtonProps) {
  const { message } = useArcoFeedback();
  const [result, setResult] = useState<ProbeOut | null>(null);
  const { runAsync: run, loading } = useRequest(
    () => probeCollector(collector.code, { params, keywords }),
    { manual: true },
  );

  async function handleProbe() {
    try {
      const data = await run();
      if (data) setResult(data);
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "试采失败");
    }
  }

  return (
    <>
      <Button
        size="small"
        icon={<FlaskConical size={14} />}
        loading={loading}
        onClick={() => void handleProbe()}
      >
        试采一页
      </Button>
      <Drawer
        visible={Boolean(result)}
        width={620}
        title={`试采结果 · ${collector.name}`}
        footer={null}
        unmountOnExit
        onCancel={() => setResult(null)}
      >
        {result && (
          <div className={styles.wizardSection}>
            <p className={styles.wizardNote}>
              抓到 {result.parsed} 条，展示前 {result.returned} 条
              {result.truncated ? "（已截断）" : ""}；耗时 {result.elapsed_ms} ms。
              {result.note ?? ""}
            </p>
            {result.items.length === 0 && (
              <div className={styles.sourceEmpty}>
                没有解析到条目：可能是参数/URL 不对，或站点已改版
              </div>
            )}
            {result.items.map((item, index) => (
              <div key={`${item.source_url}-${index}`} className={styles.previewCard}>
                <div className={styles.previewHead}>
                  <b>{item.title || "（无标题）"}</b>
                  <Tag size="small" color={item.matched ? "green" : "orange"}>
                    {item.matched ? "命中" : "未命中关键词"}
                  </Tag>
                </div>
                <div className={styles.previewLine}>
                  <span>{item.source_url}</span>
                </div>
                <div className={styles.previewLine}>
                  <span>
                    {Object.entries(item.extra)
                      .map(([field, value]) => `${field}=${String(value)}`)
                      .join(" · ") || "—"}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </Drawer>
    </>
  );
}
