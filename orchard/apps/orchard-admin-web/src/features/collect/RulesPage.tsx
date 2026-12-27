import { Button, Input, Modal, Select, Table, Tag } from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import { Plus } from "lucide-react";
import { useState } from "react";

import { formatTime } from "@orchard/shared/time";

import { useArcoFeedback } from "@/components/arco-feedback";
import { StatusPill } from "@/components/ui";

import { createRule, disableRule, listRules, testRuleMatch, updateRule } from "./services";
import type { FilterRuleOut } from "./types";
import styles from "./collect.module.scss";

const PAGE_SIZE = 20;

const RULE_CODE_OPTIONS = [
  { label: "排除词（命中即过滤）", value: "keyword_exclude" },
  { label: "包含词（未命中即过滤）", value: "keyword_include" },
];

const RULE_CODE_LABEL: Record<string, string> = {
  keyword_exclude: "排除词",
  keyword_include: "包含词",
};

/** 过滤规则与关键词：用户规则 CRUD + 试匹配（写操作升版本，跑批按当时版本落 filtered_by）。 */
export function RulesPage() {
  const { message, modal } = useArcoFeedback();
  const [page, setPage] = useState(1);
  const [editorOpen, setEditorOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [ruleCode, setRuleCode] = useState<"keyword_exclude" | "keyword_include">(
    "keyword_exclude",
  );
  const [wordsText, setWordsText] = useState("");
  const [enabled, setEnabled] = useState(true);
  const [testTitle, setTestTitle] = useState("");
  const [testSummary, setTestSummary] = useState("");

  const rulesReq = useRequest(() => listRules({ page, page_size: PAGE_SIZE }), {
    refreshDeps: [page],
  });
  const rows = rulesReq.data?.list ?? [];
  const total = rulesReq.data?.total ?? 0;

  const parsedWords = wordsText
    .split(/[,，]/)
    .map((word) => word.trim())
    .filter(Boolean);

  const { runAsync: save, loading: saving } = useRequest(
    async () => {
      if (editingId) {
        return updateRule(editingId, { name: name.trim(), words: parsedWords, enabled });
      }
      return createRule({ name: name.trim(), rule_code: ruleCode, words: parsedWords, enabled });
    },
    { manual: true },
  );

  const { runAsync: disable, loading: disabling } = useRequest(disableRule, { manual: true });

  const {
    runAsync: runTest,
    loading: testing,
    data: testResult,
  } = useRequest(testRuleMatch, { manual: true });

  function openCreate() {
    setEditingId(null);
    setName("");
    setRuleCode("keyword_exclude");
    setWordsText("");
    setEnabled(true);
    setEditorOpen(true);
  }

  function openEdit(rule: FilterRuleOut) {
    setEditingId(rule.id);
    setName(rule.name);
    setRuleCode(rule.rule_code === "keyword_include" ? "keyword_include" : "keyword_exclude");
    setWordsText(rule.words.join("，"));
    setEnabled(rule.enabled);
    setEditorOpen(true);
  }

  async function handleSave() {
    if (!name.trim()) {
      message.warning?.("请填写规则名称");
      return;
    }
    if (parsedWords.length === 0) {
      message.warning?.("至少填写一个关键词");
      return;
    }
    try {
      await save();
      message.success?.(editingId ? "规则已更新（版本 +1）" : "规则已创建");
      setEditorOpen(false);
      rulesReq.refresh();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "保存失败");
    }
  }

  function handleDisable(rule: FilterRuleOut) {
    modal.confirm?.({
      title: `停用规则「${rule.name}」`,
      content: "停用后不再参与过滤；历史记录的 filtered_by 标签仍保留该规则版本。",
      okText: "确认停用",
      onOk: async () => {
        try {
          await disable(rule.id);
          message.success?.("已停用");
          rulesReq.refresh();
        } catch (error) {
          message.error?.(error instanceof Error ? error.message : "停用失败");
        }
      },
    });
  }

  async function handleTest() {
    if (!testTitle.trim()) {
      message.warning?.("请粘贴一条标题试用");
      return;
    }
    try {
      await runTest({ title: testTitle.trim(), summary: testSummary.trim() || undefined });
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "试匹配失败");
    }
  }

  const columns: TableProps<FilterRuleOut>["columns"] = [
    { title: "名称", dataIndex: "name" },
    {
      title: "类型",
      dataIndex: "rule_code",
      width: 110,
      render: (value: string) => RULE_CODE_LABEL[value] ?? value,
    },
    {
      title: "关键词",
      dataIndex: "words",
      render: (value: string[]) => value.join("、") || "--",
    },
    { title: "版本", dataIndex: "version", width: 80, render: (value: number) => `v${value}` },
    {
      title: "状态",
      dataIndex: "enabled",
      width: 90,
      render: (value: boolean) => (
        <StatusPill tone={value ? "success" : "neutral"}>{value ? "启用" : "已停用"}</StatusPill>
      ),
    },
    {
      title: "更新时间",
      dataIndex: "updated_at",
      width: 150,
      render: (value: string) => formatTime(value, "MM-DD HH:mm"),
    },
    {
      title: "操作",
      width: 150,
      render: (_: unknown, rule: FilterRuleOut) => (
        <span style={{ display: "inline-flex", gap: 8 }}>
          <Button size="mini" onClick={() => openEdit(rule)}>
            编辑
          </Button>
          {rule.enabled && (
            <Button
              size="mini"
              status="danger"
              loading={disabling}
              onClick={() => handleDisable(rule)}
            >
              停用
            </Button>
          )}
        </span>
      ),
    },
  ];

  return (
    <div className={styles.page}>
      <section className={styles.card}>
        <div className={styles.cardHead}>
          <div>
            <h3 className={styles.cardTitle}>试匹配</h3>
            <span className={styles.cardMeta}>
              粘贴标题/摘要即时判定（内置规则先跑 + 启用中的用户规则）；不落库、不回源
            </span>
          </div>
        </div>
        <div className={styles.cardBody}>
          <div className={styles.formGrid}>
            <div className={`${styles.fieldBlock} ${styles.fieldWide}`}>
              <label>标题</label>
              <Input
                value={testTitle}
                placeholder="例如：广西砂糖橘今日产地价小幅上涨"
                onChange={setTestTitle}
              />
            </div>
            <div className={`${styles.fieldBlock} ${styles.fieldWide}`}>
              <label>摘要（可选）</label>
              <Input.TextArea
                value={testSummary}
                autoSize={{ minRows: 1, maxRows: 3 }}
                placeholder="粘贴摘要，留空只判标题"
                onChange={setTestSummary}
              />
            </div>
          </div>
          <div className={styles.testBar}>
            <Button type="primary" loading={testing} onClick={() => void handleTest()}>
              试匹配
            </Button>
            {testResult && (
              <span style={{ display: "inline-flex", gap: 8, alignItems: "center" }}>
                {testResult.filtered ? (
                  <Tag color="orange">会被过滤：{testResult.tag}</Tag>
                ) : (
                  <Tag color="green">通过（不会被规则挡掉）</Tag>
                )}
                {testResult.message && (
                  <span className={styles.pickMeta}>{testResult.message}</span>
                )}
              </span>
            )}
          </div>
        </div>
      </section>

      <section className={styles.card}>
        <div className={styles.cardHead}>
          <div>
            <h3 className={styles.cardTitle}>用户过滤规则</h3>
            <span className={styles.cardMeta}>
              共 {total} 条 · 修改即升版本，跑批按当时版本落 filtered_by 标签
            </span>
          </div>
          <Button
            type="primary"
            size="small"
            icon={<Plus size={14} />}
            onClick={openCreate}
          >
            新建规则
          </Button>
        </div>
        <div className={styles.cardBodyFlush}>
          <Table
            rowKey="id"
            size="small"
            loading={rulesReq.loading}
            columns={columns}
            data={rows}
            pagination={{
              current: page,
              pageSize: PAGE_SIZE,
              total,
              onChange: (next: number) => setPage(next),
              showTotal: true,
            }}
            noDataElement={
              <div className={styles.sourceEmpty}>
                还没有用户规则。内置规则（噪音词 / 标题过短 / 时间异常）已默认生效，可在上方试匹配验证。
              </div>
            }
          />
        </div>
      </section>

      <p className={styles.ruleTip}>
        内置规则（代码层，不可关闭）：噪音词（广告/推广/点击查看/版权所有/网站地图/无障碍）、标题少于
        8 字、发布时间在未来。用户规则在内置规则之后执行，命中即写入 filtered_by = 规则代码@版本。
      </p>

      <Modal
        visible={editorOpen}
        title={editingId ? "编辑过滤规则" : "新建过滤规则"}
        okText={editingId ? "保存（版本 +1）" : "创建"}
        confirmLoading={saving}
        onOk={() => void handleSave()}
        onCancel={() => setEditorOpen(false)}
        unmountOnExit
      >
        <div className={styles.wizardSection}>
          <div className={styles.fieldBlock}>
            <label>规则名称</label>
            <Input
              value={name}
              maxLength={60}
              placeholder="例如：排除团购促销"
              onChange={setName}
            />
          </div>
          <div className={styles.fieldBlock}>
            <label>规则类型</label>
            <Select
              value={ruleCode}
              options={RULE_CODE_OPTIONS}
              disabled={Boolean(editingId)}
              onChange={(value) =>
                setRuleCode(value === "keyword_include" ? "keyword_include" : "keyword_exclude")
              }
            />
          </div>
          <div className={styles.fieldBlock}>
            <label>关键词（以逗号分隔，可多个）</label>
            <Input
              value={wordsText}
              placeholder="例如：促销，团购"
              onChange={setWordsText}
            />
          </div>
          <div className={styles.fieldBlock}>
            <label>启用</label>
            <Select
              value={enabled ? "on" : "off"}
              options={[
                { label: "启用", value: "on" },
                { label: "停用", value: "off" },
              ]}
              onChange={(value) => setEnabled(value === "on")}
            />
          </div>
        </div>
      </Modal>
    </div>
  );
}
