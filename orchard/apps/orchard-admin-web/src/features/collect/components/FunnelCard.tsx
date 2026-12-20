import { Drawer, Table } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { useState, type ReactNode } from "react";

import block from "@/features/workbench/page-blocks.module.scss";

import type { FunnelData, FunnelDetailRow, FunnelLayer } from "../mock";
import { FUNNEL_GREENS, funnelDropText, retentionOf } from "./funnelOptions";
import styles from "./FunnelCard.module.scss";

/** 各层顶宽（viewBox 坐标）：均匀阶梯 → 对称倒金字塔，最窄层也放得下文字 */
const LAYER_WIDTHS = [250, 178, 108];

const REASON_CHIP: Record<NonNullable<FunnelDetailRow["dropReason"]>, string> = {
  通过: block.chipGreen ?? "",
  解析失败: block.chipRed ?? "",
  规则命中: block.chipAmber ?? "",
  去重命中: block.chipBlue ?? "",
};

interface FunnelCardProps {
  title: string;
  data: FunnelData;
  /** 标题右侧附加内容（如时间窗切换） */
  extra?: ReactNode;
  /** 下钻明细；不传时只给提示（汇总漏斗没有逐条明细） */
  detailRows?: FunnelDetailRow[];
  /** 无下钻明细时的说明文案 */
  detailHint?: string;
}

/** 清洗漏斗卡（总体 / 单次共用）：点击任意层打开下钻 Drawer。 */
export function FunnelCard({ title, data, extra, detailRows, detailHint }: FunnelCardProps) {
  const [active, setActive] = useState<FunnelLayer | null>(null);
  const edges = funnelDropText(data);
  const total = data.layers[0]?.count ?? 0;

  return (
    <div className={styles.card}>
      <div className={styles.head}>
        <h3>{title}</h3>
        {extra && <div className={styles.headExtra}>{extra}</div>}
      </div>
      <p className={styles.scope}>{data.scope}</p>
      <div className={styles.funnelWrap}>
        <svg viewBox="0 0 280 172" className={styles.funnelSvg} role="img">
          {data.layers.map((l, i) => {
            const wTop = LAYER_WIDTHS[i] ?? 108;
            const wBottom = LAYER_WIDTHS[i + 1] ?? Math.round(wTop * 0.52);
            const y0 = 5 + i * 56;
            const y1 = y0 + 46;
            const cx = 140;
            const dark = i === data.layers.length - 1;
            return (
              <g
                key={l.key}
                className={styles.funnelLayer}
                onClick={() => {
                  const layer = data.layers.find((x) => x.key === l.key);
                  if (layer) setActive(layer);
                }}
              >
                <polygon
                  points={`${cx - wTop / 2},${y0} ${cx + wTop / 2},${y0} ${cx + wBottom / 2},${y1} ${cx - wBottom / 2},${y1}`}
                  fill={FUNNEL_GREENS[i] ?? FUNNEL_GREENS[FUNNEL_GREENS.length - 1]}
                />
                <text
                  x={cx}
                  y={y0 + 19}
                  textAnchor="middle"
                  className={dark ? styles.funnelNameDeep : styles.funnelName}
                >
                  {l.label}
                </text>
                <text
                  x={cx}
                  y={y0 + 36}
                  textAnchor="middle"
                  className={dark ? styles.funnelNumDeep : styles.funnelNum}
                >
                  {l.count} · {retentionOf(l, data.layers[0]?.count ?? 0)}%
                </text>
                <title>{`${l.label} ${l.count} 条`}</title>
              </g>
            );
          })}
        </svg>
      </div>
      <div className={styles.losses}>
        {edges.map((e) => (
          <div key={e.edge} className={styles.lossRow}>
            <span className={styles.lossEdge}>{e.edge}</span>
            <span className={styles.lossParts}>
              {e.parts.length > 0 ? e.parts.join(" · ") : "无流失"}
              {e.total > 0 && <small className={styles.lossTotal}>（共 -{e.total}）</small>}
            </span>
          </div>
        ))}
      </div>

      <Drawer
        width={720}
        title={`漏斗下钻 · ${active?.label ?? ""}`}
        visible={!!active}
        onCancel={() => setActive(null)}
      >
        {active && (
          <FunnelDetail
            layers={data.layers}
            layer={active}
            scope={data.scope}
            total={total}
            rows={detailRows ?? []}
            hint={detailHint}
          />
        )}
      </Drawer>
    </div>
  );
}

/** 下钻明细：L1 带剔除原因列；L2 通过候选；L3 入库记录（版本徽标 + raw 指针）。 */
function FunnelDetail({
  layers,
  layer,
  scope,
  total,
  rows,
  hint,
}: {
  layers: FunnelLayer[];
  layer: FunnelLayer;
  scope: string;
  total: number;
  rows: FunnelDetailRow[];
  hint?: string;
}) {
  const retention = total > 0 ? ((layer.count / total) * 100).toFixed(1) : "0";

  const baseColumns: TableProps<FunnelDetailRow>["columns"] = [
    { title: "标题", dataIndex: "title", ellipsis: true },
    { title: "来源", dataIndex: "source", width: 130 },
    { title: "时间", dataIndex: "time", width: 96 },
  ];

  const columns: TableProps<FunnelDetailRow>["columns"] =
    layer.key === "l1"
      ? [
          ...baseColumns,
          {
            title: "剔除原因",
            dataIndex: "dropReason",
            width: 100,
            render: (_: unknown, r: FunnelDetailRow) =>
              r.dropReason ? (
                <span className={`${block.chip} ${REASON_CHIP[r.dropReason]}`}>
                  {r.dropReason}
                </span>
              ) : (
                "-"
              ),
          },
          {
            title: "命中版本",
            dataIndex: "ruleVersion",
            width: 96,
            render: (v: string | undefined) =>
              v ? <span className={`${block.chip} ${block.chipGray}`}>{v}</span> : "-",
          },
        ]
      : layer.key === "l3"
        ? [
            ...baseColumns,
            {
              title: "版本",
              dataIndex: "recordVersion",
              width: 150,
              render: (_: unknown, r: FunnelDetailRow) => (
                <span className={styles.versionGroup}>
                  <span className={`${block.chip} ${block.chipGreen}`}>{r.recordVersion}</span>
                  <span className={`${block.chip} ${block.chipGray}`}>{r.configVersion}</span>
                </span>
              ),
            },
            {
              title: "raw 指针",
              dataIndex: "rawKey",
              width: 170,
              render: (v: string | undefined, r: FunnelDetailRow) => (
                <span className={styles.rawKey} title={`${v} · sha256:${r.sha256}`}>
                  {v}
                </span>
              ),
            },
          ]
        : [
            ...baseColumns,
            {
              title: "状态",
              dataIndex: "dropReason",
              width: 100,
              render: () => (
                <span className={`${block.chip} ${block.chipGreen}`}>通过候选</span>
              ),
            },
          ];

  return (
    <div>
      <div className={styles.detailHead}>
        <span>{scope}</span>
        <span className={styles.detailCounts}>
          {layers.map((l) => (
            <span
              key={l.key}
              className={`${block.chip} ${l.key === layer.key ? block.chipGreen : block.chipGray}`}
            >
              {l.label} {l.count}
            </span>
          ))}
        </span>
      </div>
      <p className={styles.detailTip}>
        {layer.key === "l1" &&
          "L1 = raw 层候选全集；「有但 L3 没有」的记录必在此处给出剔除原因，误杀 / 误合 / 解析失败一眼定位。"}
        {layer.key === "l2" && "L2 = 通过规则且未重复的候选，待清洗终审。"}
        {layer.key === "l3" && `L3 = collect_record 最新有效版本（留存 ${retention}%），带版本徽标与 raw 指针，可回链原始记录。`}
      </p>
      {rows.length > 0 ? (
        <Table rowKey="id" size="small" columns={columns} data={rows} pagination={false} />
      ) : (
        <p className={styles.detailTip}>
          {hint ?? "该层暂无逐条明细；单条任务的原始行请在执行详情中查看。"}
        </p>
      )}
    </div>
  );
}
