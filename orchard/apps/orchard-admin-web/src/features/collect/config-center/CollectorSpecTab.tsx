import { Button, Table, Tag } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import { RefreshCw } from "lucide-react";

import { PanelCard, StatusPill, type PillTone } from "@/components/ui";
import { listCollectors } from "@/features/insight/collect-plans/services";
import type {
  CollectorOut,
  JsonSchemaProperty,
} from "@/features/insight/collect-plans/types";

import styles from "./ConfigCenterPage.module.scss";

const RISK_TONE: Record<string, PillTone> = {
  low: "success",
  medium: "warning",
  high: "danger",
};

/** 默认值展示：数组用顿号连接，空值统一破折号。 */
function paramDefaultText(value: unknown): string {
  if (value === undefined || value === null || value === "") return "—";
  if (Array.isArray(value)) return value.length === 0 ? "—" : value.join("、");
  return String(value);
}

function paramTypeText(prop: JsonSchemaProperty): string {
  if (prop.type === "array") return `array<${prop.items?.type ?? "string"}>`;
  return prop.type ?? "string";
}

function pacingText(collector: CollectorOut): string {
  const pacing = collector.pacing;
  const runs = pacing.daily_runs > 0 ? `${pacing.daily_runs} 次/日` : "不限次";
  const items = pacing.daily_items > 0 ? `${pacing.daily_items} 条/日` : "不限量";
  return `${runs} · ${items} · ≤${pacing.max_keywords} 关键词`;
}

interface ParamRow {
  name: string;
  type: string;
  required: boolean;
  defaultValue: string;
  desc: string;
}

/** 展开行：参数 schema + 可用字段（只读，采集计划里按此渲染输入表单）。 */
function CollectorDetail({ collector }: { collector: CollectorOut }) {
  const required = collector.params_schema.required ?? [];
  const rows: ParamRow[] = Object.entries(collector.params_schema.properties ?? {}).map(
    ([name, prop]) => ({
      name,
      type: paramTypeText(prop),
      required: required.includes(name),
      defaultValue: paramDefaultText(prop.default),
      desc: prop.description ?? prop.title ?? "—",
    }),
  );

  return (
    <div className={styles.detail}>
      {collector.notes && <p className={styles.detailNotes}>{collector.notes}</p>}

      <div className={styles.detailTitle}>输入参数</div>
      {rows.length === 0 ? (
        <span className={styles.hint}>该采集器无输入参数</span>
      ) : (
        <Table
          rowKey="name"
          size="mini"
          pagination={false}
          data={rows}
          columns={[
            {
              title: "参数",
              dataIndex: "name",
              width: 160,
              render: (name: string) => <span className={styles.paramName}>{name}</span>,
            },
            {
              title: "类型",
              dataIndex: "type",
              width: 110,
              render: (value: string) => (
                <span className={styles.collectorCode}>{value}</span>
              ),
            },
            {
              title: "必填",
              dataIndex: "required",
              width: 70,
              render: (value: boolean) =>
                value ? (
                  <StatusPill tone="warning">必填</StatusPill>
                ) : (
                  <span className={styles.muted}>可选</span>
                ),
            },
            {
              title: "默认值",
              dataIndex: "defaultValue",
              width: 200,
              render: (value: string) => (
                <span className={styles.collectorCode}>{value}</span>
              ),
            },
            {
              title: "说明",
              dataIndex: "desc",
              render: (value: string) => (
                <span className={styles.detailNotes}>{value}</span>
              ),
            },
          ]}
        />
      )}

      <div className={styles.detailTitle}>可采字段</div>
      <div className={styles.fieldTags}>
        {collector.available_fields.map((field) => (
          <Tag
            key={field}
            size="small"
            color={collector.required_fields.includes(field) ? "green" : "gray"}
          >
            {field}
            {collector.required_fields.includes(field) ? "（必选）" : ""}
          </Tag>
        ))}
      </div>
    </div>
  );
}

/** 采集器配置：能力清单（参数 schema / 可采字段 / 风险与礼貌参数），只读。 */
export function CollectorSpecTab() {
  const { data, loading, refresh } = useRequest(listCollectors);

  const columns: TableProps<CollectorOut>["columns"] = [
    {
      title: "采集器",
      dataIndex: "name",
      width: 200,
      render: (value: string, record) => (
        <div>
          <div className={styles.collectorName}>{value}</div>
          <div className={styles.collectorCode}>{record.code}</div>
        </div>
      ),
    },
    {
      title: "类型",
      dataIndex: "collector_type",
      width: 130,
      render: (value: string) => <Tag size="small">{value}</Tag>,
    },
    {
      title: "风险档",
      dataIndex: "risk_level",
      width: 90,
      render: (value: string) => (
        <StatusPill tone={RISK_TONE[value] ?? "neutral"}>{value}</StatusPill>
      ),
    },
    {
      title: "礼貌参数",
      dataIndex: "pacing",
      render: (_: unknown, record) => (
        <span className={styles.collectorCode}>{pacingText(record)}</span>
      ),
    },
    {
      title: "参数",
      dataIndex: "params_schema",
      width: 90,
      render: (_: unknown, record) => (
        <span className={styles.muted}>
          {Object.keys(record.params_schema.properties ?? {}).length} 个
        </span>
      ),
    },
  ];

  return (
    <div className={styles.tab}>
      <p className={styles.hint}>
        参数 schema 由后端采集器能力清单下发，采集计划里选择采集器后按此渲染输入表单；
        此处只读展示，计划内的参数覆写不改变采集器默认值。
      </p>
      <PanelCard
        flat
        flush
        title="采集器能力清单"
        extra={
          <Button size="mini" icon={<RefreshCw size={13} />} onClick={() => refresh()}>
            刷新
          </Button>
        }
      >
        <Table
          rowKey="code"
          size="small"
          loading={loading}
          columns={columns}
          data={data ?? []}
          pagination={false}
          expandedRowRender={(record) => <CollectorDetail collector={record} />}
        />
      </PanelCard>
    </div>
  );
}
