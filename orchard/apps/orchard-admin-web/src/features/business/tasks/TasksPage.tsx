import { Button, Card, Modal } from "@arco-design/web-react";
import { Plus } from "lucide-react";
import { useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";
import block from "@/features/workbench/page-blocks.module.scss";

import { taskList, type TaskItem } from "../mock";
import styles from "./TasksPage.module.scss";

const BOARD_STATUSES: TaskItem["status"][] = ["planned", "doing", "done"];

const STATUS_LABEL: Record<TaskItem["status"], string> = {
  planned: "待开始",
  doing: "执行中",
  done: "已完成",
};

const STATUS_CHIP: Record<TaskItem["status"], string> = {
  planned: block.chipAmber ?? "",
  doing: block.chipGreen ?? "",
  done: block.chipGray ?? "",
};

/** 生产经营 · 农事排产：三列看板 + 新建任务。mock 数据（无支付/库存联动口径）。 */
export function TasksPage() {
  const { message } = useArcoFeedback();
  const [modalOpen, setModalOpen] = useState(false);

  return (
    <div className={styles.page}>
      <div className={styles.toolbar}>
        <span className={styles.summary}>
          共 {taskList.length} 条任务 · 今日 {taskList.filter((t) => t.status !== "done").length} 条待推进
        </span>
        <Button type="primary" icon={<Plus size={14} />} onClick={() => setModalOpen(true)}>
          新建任务
        </Button>
      </div>

      <div className={styles.board}>
        {BOARD_STATUSES.map((status) => (
          <Card key={status} title={STATUS_LABEL[status]} className={styles.boardCol}>
            <div className={styles.cardList}>
              {taskList
                .filter((t) => t.status === status)
                .map((task) => (
                  <div className={styles.taskCard} key={task.id}>
                    <b className={styles.taskTitle}>{task.title}</b>
                    <div className={styles.taskMeta}>
                      {task.plot} · {task.assignee}
                    </div>
                    <div className={styles.taskFoot}>
                      <span className={styles.taskTime}>{task.time}</span>
                      <span className={`${block.chip} ${STATUS_CHIP[task.status]}`}>{STATUS_LABEL[task.status]}</span>
                    </div>
                  </div>
                ))}
              {taskList.filter((t) => t.status === status).length === 0 && (
                <div className={styles.emptyCol}>暂无{STATUS_LABEL[status]}任务</div>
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
