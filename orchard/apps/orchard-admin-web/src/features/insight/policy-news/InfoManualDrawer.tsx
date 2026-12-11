import {
  Button,
  DatePicker,
  Drawer,
  Form,
  Input,
  Select,
  Space,
} from "@arco-design/web-react";
import { useRequest } from "ahooks";
import dayjs from "dayjs";

import { useArcoFeedback } from "@/components/arco-feedback";

import { createInfo } from "./services";
import type { InfoType } from "./types";

interface InfoManualDrawerProps {
  visible: boolean;
  onClose: () => void;
  /** 保存成功后刷新列表。 */
  onSaved: () => void;
}

const TYPE_OPTIONS: { label: string; value: InfoType }[] = [
  { label: "政策", value: "policy" },
  { label: "资讯", value: "news" },
  { label: "预警", value: "alarm" },
];

/** 人工录入政策/资讯抽屉：只存摘要与来源链接，按指纹去重。 */
export function InfoManualDrawer({ visible, onClose, onSaved }: InfoManualDrawerProps) {
  const { message } = useArcoFeedback();
  const [form] = Form.useForm();
  const { loading, runAsync } = useRequest(createInfo, { manual: true });

  async function handleSubmit() {
    try {
      const values = (await form.validate()) as Record<string, unknown>;
      await runAsync({
        info_type: values.info_type as InfoType,
        title: String(values.title ?? "").trim(),
        summary: values.summary ? String(values.summary).trim() : undefined,
        source_url: String(values.source_url ?? "").trim(),
        author: values.author ? String(values.author).trim() : undefined,
        published_at: values.published_at
          ? dayjs(String(values.published_at)).toISOString()
          : undefined,
      });
      message.success?.("政策/资讯已录入");
      form.resetFields();
      onSaved();
      onClose();
    } catch (error) {
      if (error instanceof Error) message.error?.(error.message);
    }
  }

  return (
    <Drawer
      title="手工录入政策/资讯"
      visible={visible}
      width={420}
      onCancel={onClose}
      unmountOnExit
      footer={
        <Space>
          <Button onClick={onClose}>取消</Button>
          <Button type="primary" loading={loading} onClick={handleSubmit}>
            保存
          </Button>
        </Space>
      }
    >
      <Form
        form={form}
        layout="vertical"
        initialValues={{ info_type: "policy", published_at: dayjs().format("YYYY-MM-DD HH:mm:ss") }}
      >
        <Form.Item
          label="类型"
          field="info_type"
          rules={[{ required: true, message: "选择类型" }]}
        >
          <Select options={TYPE_OPTIONS} />
        </Form.Item>
        <Form.Item
          label="标题"
          field="title"
          rules={[{ required: true, message: "填写标题" }]}
        >
          <Input placeholder="如：2027 年苹果种植补贴申报通知" maxLength={200} />
        </Form.Item>
        <Form.Item label="摘要（可选，不存原文）" field="summary">
          <Input.TextArea
            placeholder="三两句话概括，便于列表浏览"
            maxLength={2000}
            autoSize={{ minRows: 3, maxRows: 6 }}
          />
        </Form.Item>
        <Form.Item label="来源链接（用于去重）" field="source_url">
          <Input placeholder="https://…" maxLength={500} />
        </Form.Item>
        <Form.Item label="来源单位（可选）" field="author">
          <Input placeholder="自治区农业农村厅" maxLength={128} />
        </Form.Item>
        <Form.Item label="发布时间" field="published_at">
          <DatePicker showTime format="YYYY-MM-DD HH:mm:ss" style={{ width: "100%" }} />
        </Form.Item>
      </Form>
    </Drawer>
  );
}
