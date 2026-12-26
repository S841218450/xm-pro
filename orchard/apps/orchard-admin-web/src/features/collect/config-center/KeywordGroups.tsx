import { Button, Input, Switch, Table, Tag } from "@arco-design/web-react";
import { FlaskConical } from "lucide-react";
import { useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";
import block from "@/features/workbench/page-blocks.module.scss";

import { keywordGroups, type KeywordGroup } from "../mock";
import styles from "../collect.module.scss";

/** 关键词组（mock 期占位：配置中心「关键词库」标签页复用；后端关键词接口接入后替换）。 */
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
