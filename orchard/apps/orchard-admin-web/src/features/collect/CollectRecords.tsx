import { Select, Table } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import { useState } from "react";

import { formatTime } from "@orchard/shared/time";

import { FilterField } from "@/components/FilterField/FilterField";
import { SegmentControl, StatusPill, type PillTone } from "@/components/ui";
import { listInfos } from "@/features/insight/policy-news/services";
import type { InfoItem, InfoType } from "@/features/insight/policy-news/types";
import { listPriceVarieties } from "@/features/insight/services";
import type { PriceVariety } from "@/features/insight/types";

import styles from "./collect.module.scss";

const INFO_PAGE_SIZE = 10;

const INFO_LABEL: Record<string, string> = {
  policy: "政策",
  news: "资讯",
  alarm: "预警",
  research: "研究",
  knowledge: "知识",
};

const INFO_TONE: Record<string, PillTone> = {
  policy: "primary",
  news: "success",
  alarm: "warning",
  research: "info",
  knowledge: "info",
};

const INFO_TYPE_OPTIONS = [
  { label: "全部类型", value: "" },
  { label: "政策", value: "policy" },
  { label: "资讯", value: "news" },
  { label: "预警", value: "alarm" },
  { label: "知识", value: "knowledge" },
];

const PRICE_CATEGORY_LABEL: Record<string, string> = {
  produce: "产地价",
  fertilizer: "化肥",
  pesticide: "农药",
  index: "指数",
};

function InfoRecords() {
  const [page, setPage] = useState(1);
  const [infoType, setInfoType] = useState("");

  const { data, loading } = useRequest(
    () =>
      listInfos({
        page,
        page_size: INFO_PAGE_SIZE,
        info_type: infoType ? (infoType as InfoType) : undefined,
      }),
    { refreshDeps: [page, infoType] },
  );

  const columns: TableProps<InfoItem>["columns"] = [
    {
      title: "入库时间",
      dataIndex: "first_seen_at",
      width: 110,
      render: (value: string) => formatTime(value, "MM-DD HH:mm"),
    },
    {
      title: "类型",
      dataIndex: "info_type",
      width: 76,
      render: (value: string) => (
        <StatusPill tone={INFO_TONE[value] ?? "neutral"}>
          {INFO_LABEL[value] ?? value}
        </StatusPill>
      ),
    },
    {
      title: "标题",
      dataIndex: "title",
      ellipsis: true,
      render: (value: string, row: InfoItem) =>
        row.source_url ? (
          <a href={row.source_url} target="_blank" rel="noreferrer">
            {value}
          </a>
        ) : (
          value
        ),
    },
    {
      title: "来源",
      dataIndex: "author",
      width: 150,
      render: (value: string | null) => value ?? "-",
    },
    {
      title: "已读",
      dataIndex: "is_read",
      width: 76,
      render: (value: boolean) => (
        <StatusPill tone={value ? "neutral" : "primary"}>{value ? "已读" : "未读"}</StatusPill>
      ),
    },
  ];

  return (
    <div>
      <div className={styles.triggerBar}>
        <FilterField label="类型" active={Boolean(infoType)} style={{ width: 140 }}>
          <Select
            size="small"
            value={infoType}
            options={INFO_TYPE_OPTIONS}
            onChange={(value) => {
              setInfoType(value);
              setPage(1);
            }}
          />
        </FilterField>
      </div>
      <Table
        rowKey="id"
        size="small"
        loading={loading}
        columns={columns}
        data={data?.list ?? []}
        pagination={{
          current: page,
          pageSize: INFO_PAGE_SIZE,
          total: data?.total ?? 0,
          showTotal: true,
          onChange: (next) => setPage(next),
        }}
      />
    </div>
  );
}

function PriceRecords() {
  const { data, loading } = useRequest(() => listPriceVarieties({ days: 90 }));

  const columns: TableProps<PriceVariety>["columns"] = [
    {
      title: "品种",
      dataIndex: "variety",
      width: 130,
      render: (value: string) => <b>{value}</b>,
    },
    {
      title: "分类",
      dataIndex: "category",
      width: 96,
      render: (value: string | undefined) =>
        value ? (
          <StatusPill tone={value === "produce" ? "success" : "info"}>
            {PRICE_CATEGORY_LABEL[value] ?? value}
          </StatusPill>
        ) : (
          "-"
        ),
    },
    {
      title: "地区",
      dataIndex: "regions",
      render: (value: string[]) => (value.length > 0 ? value.join("、") : "-"),
    },
    {
      title: "最新价",
      dataIndex: "latest_price",
      width: 130,
      render: (value: string, row: PriceVariety) => `${value} ${row.unit}`,
    },
    { title: "采样数", dataIndex: "samples", width: 90 },
    {
      title: "最新时间",
      dataIndex: "latest_at",
      width: 120,
      render: (value: string) => formatTime(value, "MM-DD HH:mm"),
    },
  ];

  return (
    <Table
      rowKey={(row: PriceVariety) => `${row.category ?? ""}:${row.variety}`}
      size="small"
      loading={loading}
      columns={columns}
      data={data ?? []}
      pagination={{ pageSize: 10, showTotal: true }}
    />
  );
}

/** 记录页签：政策资讯 + 价格行情（真实入库结果）。 */
export function RecordList() {
  const [kind, setKind] = useState<"info" | "price">("info");

  return (
    <div>
      <div className={styles.triggerBar}>
        <SegmentControl<"info" | "price">
          options={[
            { label: "政策资讯", value: "info" },
            { label: "价格行情", value: "price" },
          ]}
          value={kind}
          onChange={setKind}
        />
        <span className={styles.cardSub}>重新清洗需后端重放接口，暂未开放</span>
      </div>
      {kind === "info" ? <InfoRecords /> : <PriceRecords />}
    </div>
  );
}
