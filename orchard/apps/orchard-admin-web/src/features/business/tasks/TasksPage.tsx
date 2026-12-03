import { Button, Card, Modal } from "@arco-design/web-react";
import { Plus } from "lucide-react";
import { useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";
import block from "@/features/workbench/page-blocks.module.scss";

import { taskList, type TaskItem } from "../mock";
import styles from "./TasksPage.module.scss";

const COLUMNS: { status: TaskItem["status"]; title: string }[] = [
  { status: "待开始", title: "待开始" },
  { status: "执行中", title: "执行中" },
  { status: "已完成", title: "已完成" },
];

const STATUS_CHIP: Record<TaskItem["status"], string> = {
  待开始: block.chipAmber ?? "",
  执行中: block.chipGreen ?? "",
  已完成: block.chipGray ?? "",
};

/** 生产经营 · 农事排产：三列看板 + 新建任务。mock 数据（无支付/库存联动口径）。 */
export function TasksPage() {
  const { message } = useArcoFeedback();
  const [modalOpen, setModalOpen] = useState(false);

  return (
    <div className={styles.page}>
      <div className={styles.toolbar}>
        <span className={styles.summary}>
          共 {taskList.length} 条任务 · 今日 {taskList.filter((t) => t.status !== "已完成").length} 条待推进
        </span>
        <Button type="primary" icon={<Plus size={14} />} onClick={() => setModalOpen(true)}>
          新建任务
        </Button>
      </div>

      <div className={styles.board}>
        {COLUMNS.map((col) => (
          <Card key={col.status} title={col.title} className={styles.boardCol}>
            <div className={styles.cardList}>
              {taskList
                .filter((t) => t.status === col.status)
                .map((task) => (
                  <div className={styles.taskCard} key={task.id}>
                    <b className={styles.taskTitle}>{task.title}</b>
                    <div className={styles.taskMeta}>
                      {task.plot} · {task.assignee}
                    </div>
                    <div className={styles.taskFoot}>
                      <span className={styles.taskTime}>{task.time}</span>
                      <span className={`${block.chip} ${STATUS_CHIP[task.status]}`}>{task.status}</span>
                    </div>
                  </div>
                ))}
              {taskList.filter((t) => t.status === col.status).length === 0 && (
                <div className={styles.emptyCol}>暂无{col.title}任务</div>
              )}
            </div>
          </Card>
        ))}
      </div>

      <Modal
        title="新建农事任务"
        visible={modalOpen}
        onCancel={() => setModalOpen(false)}
        okText="保存草稿"
        onOk={() => {
          setModalOpen(false);
          message.info?.("表单骨架 · 后端任务模块落地后接入保存");
        }}
      >
        <div className={styles.formHint}>
          表单字段：地块选择 / 任务类型 / 计划时段 / 班组 / 备注 —— 待 production 模块接口定稿后接入。
        </div>
      </Modal>
    </div>
  );
}
