import {
  Button,
  DatePicker,
  Drawer,
  Form,
  Input,
  InputNumber,
  Space,
} from "@arco-design/web-react";
import { useRequest } from "ahooks";
import dayjs from "dayjs";

import { useArcoFeedback } from "@/components/arco-feedback";

import { createManualPrice } from "./services";

interface PriceManualDrawerProps {
  visible: boolean;
  onClose: () => void;
  /** 保存成功后刷新趋势/品种列表。 */
  onSaved: () => void;
}

/** 人工录入行情抽屉：采集关闭时的回退入口（不覆盖既有采样，同一时刻重复报冲突）。 */
export function PriceManualDrawer({ visible, onClose, onSaved }: PriceManualDrawerProps) {
  const { message } = useArcoFeedback();
  const [form] = Form.useForm();
  const { loading, runAsync } = useRequest(createManualPrice, { manual: true });

  async function handleSubmit() {
    try {
      const values = (await form.validate()) as Record<string, unknown>;
      await runAsync({
        variety: String(values.variety ?? "").trim(),
        region: String(values.region ?? "").trim(),
        price: String(values.price),
        unit: String(values.unit ?? "元/斤").trim(),
        sample_at: dayjs(String(values.sample_at)).toISOString(),
        source_url: String(values.source_url ?? "").trim(),
      });
      message.success?.("行情已录入");
      form.resetFields();
      onSaved();
      onClose();
    } catch (error) {
      // 表单校验失败由 Form 自己提示；只有请求错误需要 toast
      if (error instanceof Error) message.error?.(error.message);
    }
  }

  return (
    <Drawer
      title="手工录入行情"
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
        initialValues={{ unit: "元/斤", sample_at: dayjs().format("YYYY-MM-DD HH:mm:ss") }}
      >
        <Form.Item
          label="品种"
          field="variety"
          rules={[{ required: true, message: "填写品种，如 红富士" }]}
        >
          <Input placeholder="红富士" maxLength={64} />
        </Form.Item>
        <Form.Item
          label="产地"
          field="region"
          rules={[{ required: true, message: "填写产地，如 山东烟台" }]}
        >
          <Input placeholder="山东烟台" maxLength={64} />
        </Form.Item>
        <Form.Item
          label="价格"
          field="price"
          rules={[{ required: true, message: "填写价格" }]}
        >
          <InputNumber min={0.01} precision={2} placeholder="4.82" style={{ width: "100%" }} />
        </Form.Item>
        <Form.Item
          label="单位"
          field="unit"
          rules={[{ required: true, message: "填写单位" }]}
        >
          <Input placeholder="元/斤" maxLength={16} />
        </Form.Item>
        <Form.Item
          label="采样时间"
          field="sample_at"
          rules={[{ required: true, message: "选择采样时间" }]}
        >
          <DatePicker showTime format="YYYY-MM-DD HH:mm:ss" style={{ width: "100%" }} />
        </Form.Item>
        <Form.Item label="来源链接（可选）" field="source_url">
          <Input placeholder="https://…" maxLength={500} />
        </Form.Item>
      </Form>
    </Drawer>
  );
}
