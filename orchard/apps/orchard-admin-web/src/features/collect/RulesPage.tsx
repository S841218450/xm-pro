import { Button, Input, Switch, Table, Tabs, Tag, InputNumber } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { FlaskConical } from "lucide-react";
import { useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";
import block from "@/features/workbench/page-blocks.module.scss";

import {
  dedupRule,
  filterRules,
  keywordGroups,
  whitelistSites,
  type FilterRule,
  type KeywordGroup,
  type WhitelistSite,
} from "./mock";
import styles from "./collect.module.scss";

/* ---------- Tab 1：关键词组（配置中心复用同一实现） ---------- */
export function KeywordGroups() {
  const [groups, setGroups] = useState<KeywordGroup[]>(keywordGroups);
  const [testText, setTestText] = useState("");
  const [testResult, setTestResult] = useState<KeywordGroup[] | null>(null);
  const { message } = useArcoFeedback();

  function runTest() {
    if (!testText.trim()) {
      message.warning?.("请粘贴一段 HTML 或标题文本");
      return;
    }
    const hit = groups.filter((g) =>
      g.words.some((w) => testText.toLowerCase().includes(w.toLowerCase())),
    );
    setTestResult(hit);
  }

  return (
    <div>
      <Table
        rowKey="id"
        size="small"
        data={groups}
        pagination={false}
        columns={[
          { title: "组名", dataIndex: "name", width: 130, render: (v: string) => <b>{v}</b> },
          {
            title: "类别",
            dataIndex: "category",
            width: 90,
            render: (v: KeywordGroup["category"]) => (
              <span className={`${block.chip} ${block.chipBlue}`}>{v}</span>
            ),
          },
          {
            title: "组内关键词（OR，组间 AND）",
            dataIndex: "words",
            render: (v: string[]) => (
              <span className={styles.keywordWords}>
                {v.map((w) => (
                  <Tag key={w} size="small" color="green">
                    {w}
                  </Tag>
                ))}
              </span>
            ),
          },
          { title: "作用域", dataIndex: "scope", width: 130 },
          {
            title: "版本",
            dataIndex: "version",
            width: 90,
            render: (v: string) => <span className={`${block.chip} ${block.chipGray}`}>{v}</span>,
          },
          {
            title: "启用",
            dataIndex: "enabled",
            width: 70,
            render: (v: boolean, r: KeywordGroup) => (
              <Switch
                size="small"
                checked={v}
                onChange={(next) =>
                  setGroups((list) =>
                    list.map((g) => (g.id === r.id ? { ...g, enabled: next as boolean } : g)),
                  )
                }
              />
            ),
          },
        ]}
      />

      <div className={styles.detailSection}>
        <h4>匹配测试（不落库）</h4>
        <div className={styles.testPanel}>
          <Input.TextArea
            placeholder="粘贴一段 HTML / 标题，即时试匹配关键词组"
            value={testText}
            onChange={setTestText}
            autoSize={{ minRows: 2, maxRows: 5 }}
          />
          <Button
            size="small"
            type="primary"
            icon={<FlaskConical size={13} />}
            style={{ marginTop: 8 }}
            onClick={runTest}
          >
            试匹配
          </Button>
          {testResult && (
            <div className={styles.testResult}>
              命中 {testResult.length} 个关键词组：
              <div className={styles.matchChips}>
                {testResult.length === 0 ? (
                  <span className={`${block.chip} ${block.chipRed}`}>未命中任何关键词组</span>
                ) : (
                  testResult.map((g) => (
                    <span key={g.id} className={`${block.chip} ${block.chipGreen}`}>
                      {g.name}
                    </span>
                  ))
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

/* ---------- Tab 2：过滤规则 ---------- */
function FilterRules() {
  const [rules, setRules] = useState<FilterRule[]>(filterRules);
  const { message } = useArcoFeedback();

  const columns: TableProps<FilterRule>["columns"] = [
    {
      title: "模式",
      dataIndex: "mode",
      width: 70,
      render: (v: FilterRule["mode"]) => (
        <span className={`${block.chip} ${v === "包含" ? block.chipGreen : block.chipRed}`}>{v}</span>
      ),
    },
    { title: "目标", dataIndex: "target", width: 80 },
    { title: "匹配模式", dataIndex: "pattern" },
    { title: "作用域", dataIndex: "scope", width: 130 },
    {
      title: "版本",
      dataIndex: "version",
      width: 90,
      render: (v: string) => <span className={`${block.chip} ${block.chipGray}`}>{v}</span>,
    },
    {
      title: "启用",
      dataIndex: "enabled",
      width: 80,
      render: (v: boolean, r: FilterRule) => (
        <Switch
          size="small"
          checked={v}
          onChange={(next) => {
            if (r.builtin && !next) {
              message.warning?.("内置规则不可停用之外的删除操作，仅可停用");
            }
            setRules((list) =>
              list.map((rule) => (rule.id === r.id ? { ...rule, enabled: next as boolean } : rule)),
            );
          }}
        />
      ),
    },
  ];

  return (
    <Table rowKey="id" size="small" columns={columns} data={rules} pagination={false} />
  );
}

/* ---------- Tab 3：政策白名单 ---------- */
function PolicyWhitelist() {
  const [sites, setSites] = useState<WhitelistSite[]>(whitelistSites);

  const columns: TableProps<WhitelistSite>["columns"] = [
    { title: "站点", dataIndex: "name", width: 200 },
    { title: "域名", dataIndex: "domain", render: (v: string) => <span className={styles.mono}>{v}</span> },
    { title: "配套解析器", dataIndex: "parser", width: 150 },
    {
      title: "启用",
      dataIndex: "enabled",
      width: 70,
      render: (v: boolean, r: WhitelistSite) => (
        <Switch
          size="small"
          checked={v}
          onChange={(next) =>
            setSites((list) =>
              list.map((s) => (s.id === r.id ? { ...s, enabled: next as boolean } : s)),
            )
          }
        />
      ),
    },
  ];

  return (
    <div>
      <p className={styles.paramHint}>
        广西站群目标站点清单（与通用 TRS 解析器配套）：白名单外来源不入政策库。
      </p>
      <Table rowKey="id" size="small" columns={columns} data={sites} pagination={false} />
    </div>
  );
}

/* ---------- Tab 4：去重规则 ---------- */
function DedupRules() {
  const [similarity, setSimilarity] = useState(dedupRule.titleSimilarity);

  return (
    <div>
      <p className={styles.paramHint}>
        URL 规范化规则 + 标题相似度阈值，均在清洗重放时计算（raw 层不做业务判断）。
      </p>
      <div className={styles.versionRow} style={{ marginBottom: 16 }}>
        <span className={`${block.chip} ${block.chipGray}`}>{dedupRule.version}</span>
        <span>当前生效版本</span>
      </div>
      <div className={styles.detailSection}>
        <h4>URL 规范化规则</h4>
        <div className={styles.keywordWords}>
          {dedupRule.urlNormalize.map((r) => (
            <span key={r} className={`${block.chip} ${block.chipBlue}`}>
              {r}
            </span>
          ))}
        </div>
      </div>
      <div className={styles.detailSection}>
        <h4>标题相似度阈值</h4>
        <InputNumber
          value={similarity}
          min={0.5}
          max={1}
          step={0.01}
          onChange={(v) => setSimilarity(Number(v ?? 0.92))}
        />
        <span style={{ marginLeft: 12, fontSize: 12, color: "#86909c" }}>
          相似度 ≥ {similarity.toFixed(2)} 判定为重复
        </span>
      </div>
    </div>
  );
}

/** 过滤规则与关键词：决定"采什么、留什么"，规则全版本化。mock 数据。 */
export function RulesPage() {
  return (
    <div className={styles.page}>
      <p className={styles.paramHint}>
        规则配置后端接口尚未接入：本页关键词组、过滤规则、政策白名单与去重规则均为示意数据，
        开关与编辑不会持久化，也不会影响实际采集。
      </p>
      <div className={block.card}>
        <Tabs defaultActiveTab="keywords">
          <Tabs.TabPane title="关键词组" key="keywords">
            <KeywordGroups />
          </Tabs.TabPane>
          <Tabs.TabPane title="过滤规则" key="rules">
            <FilterRules />
          </Tabs.TabPane>
          <Tabs.TabPane title="政策来源白名单" key="whitelist">
            <PolicyWhitelist />
          </Tabs.TabPane>
          <Tabs.TabPane title="去重规则" key="dedup">
            <DedupRules />
          </Tabs.TabPane>
        </Tabs>
      </div>
    </div>
  );
}
