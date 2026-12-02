import { Button, Card, Descriptions, Space, Tag } from "@arco-design/web-react";
import { AlertTriangle, BellRing, CheckCircle2, RefreshCw } from "lucide-react";

import { useArcoFeedback } from "@/components/arco-feedback";

import { useHealth } from "./hooks/useHealth";
import styles from "./DashboardPage.module.scss";

export function DashboardPage() {
  const { data, loading, refresh } = useHealth();
  const { message, notification, modal } = useArcoFeedback();

  return (
    <div className={styles.page}>
      <Card
        title={
          <span className={styles.title}>
            <i className={styles.dot} />
            工作台
          </span>
        }
      >
        <p>
          认证与主数据已接入：可维护果园/地块/品种（左侧菜单）。生产/采收/库存等业务模块按架构 M1+ 批次接入。
        </p>
      </Card>

      <Card
        title="服务状态"
        extra={
          <Button size="small" icon={<RefreshCw size={14} />} loading={loading} onClick={refresh}>
            刷新
          </Button>
        }
      >
        <Descriptions
          column={2}
          border
          data={[
            { label: "状态", value: <Tag color="green">{data?.status ?? "-"}</Tag> },
            { label: "环境", value: data?.env ?? "-" },
            { label: "后端版本", value: data?.version ?? "-" },
            { label: "请求 ID", value: data?.request_id ?? "-" },
          ]}
        />
      </Card>

      <Card title="反馈组件自检（Message / Notification / Modal）">
        <Space size="medium">
          <Button icon={<CheckCircle2 size={14} />} onClick={() => message.success?.("Message 提示正常")}>
            Message
          </Button>
          <Button
            icon={<BellRing size={14} />}
            onClick={() => notification.info?.({ title: "通知", content: "Notification 通道正常" })}
          >
            Notification
          </Button>
          <Button
            icon={<AlertTriangle size={14} />}
            onClick={() => modal.confirm?.({ title: "确认", content: "Modal 通道正常，是否继续？" })}
          >
            Modal
          </Button>
        </Space>
      </Card>
    </div>
  );
}
