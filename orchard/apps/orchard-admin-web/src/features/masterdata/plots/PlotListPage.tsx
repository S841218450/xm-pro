import {
  Button,
  Card,
  Form,
  Input,
  InputNumber,
  Modal,
  Select,
  Space,
  Table,
} from "@arco-design/web-react";
import type { TableProps } from "@arco-design/web-react";
import { useRequest } from "ahooks";
import dayjs from "dayjs";
import { Pencil, Plus, RefreshCw, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";

import { useArcoFeedback } from "@/components/arco-feedback";
import { FilterField } from "@/components/FilterField/FilterField";

import styles from "../masterdata.module.scss";
import {
  createPlot,
  deletePlot,
  listFarms,
  listPlots,
  updatePlot,
} from "../services";
import type { Plot, PlotInput } from "../types";

const PAGE_SIZE = 10;

interface PlotFormValues {
  farm_id: string;
  name: string;
  area_mu?: number;
  soil_type?: string;
}

/** 地块管理：按果园筛选；新建/编辑/软删。 */
export function PlotListPage() {
  const { message, modal } = useArcoFeedback();
  const [form] = Form.useForm<PlotFormValues>();
  const [keyword, setKeyword] = useState("");
  const [farmFilter, setFarmFilter] = useState<string | undefined>(undefined);
  const [page, setPage] = useState(1);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Plot | null>(null);
  const [saving, setSaving] = useState(false);

  const { data: farms } = useRequest(() => listFarms({ page: 1, page_size: 100 }));
  const farmNameMap = useMemo(() => {
    const map = new Map<string, string>();
    (farms?.list ?? []).forEach((farm) => map.set(farm.id, farm.name));
    return map;
  }, [farms]);

  const { data, loading, refresh } = useRequest(
    () => listPlots({ page, page_size: PAGE_SIZE, keyword, farm_id: farmFilter }),
    { refreshDeps: [page, keyword, farmFilter] }
  );

  const farmOptions = (farms?.list ?? []).map((farm) => ({
    label: farm.name,
    value: farm.id,
  }));

  function openCreate() {
    setEditing(null);
    form.resetFields();
    if (farmFilter) {
      form.setFieldsValue({ farm_id: farmFilter });
    }
    setModalOpen(true);
  }

  function openEdit(record: Plot) {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      farm_id: record.farm_id,
      name: record.name,
      area_mu: record.area_mu === null ? undefined : Number(record.area_mu),
      soil_type: record.soil_type ?? "",
    });
    setModalOpen(true);
  }

  async function handleSubmit() {
    let values: PlotFormValues;
    try {
      values = await form.validate();
    } catch {
      return;
    }
    setSaving(true);
    try {
      const payload: PlotInput = {
        farm_id: values.farm_id,
        name: values.name,
        area_mu: values.area_mu === undefined ? undefined : values.area_mu.toFixed(2),
        soil_type: values.soil_type || undefined,
      };
      if (editing) {
        // 所属果园创建后不迁移（首版约束，避免批次/树档案漂移）
        const { farm_id: _ignored, ...rest } = payload;
        await updatePlot(editing.id, rest);
        message.success?.("地块已更新");
      } else {
        await createPlot(payload);
        message.success?.("地块已创建");
      }
      setModalOpen(false);
      refresh();
    } catch (error) {
      message.error?.(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  }

  function confirmDelete(record: Plot) {
    modal.confirm?.({
      title: "删除地块",
      content: `确认删除「${record.name}」？软删后列表不再显示。`,
      okText: "删除",
      okButtonProps: { status: "danger" },
      onOk: async () => {
        try {
          await deletePlot(record.id);
          message.success?.("已删除");
          refresh();
        } catch (error) {
          message.error?.(error instanceof Error ? error.message : "删除失败");
        }
      },
    });
  }

  const columns: TableProps<Plot>["columns"] = [
    { title: "地块名称", dataIndex: "name" },
    {
      title: "所属果园",
      dataIndex: "farm_id",
      render: (value: string) => farmNameMap.get(value) ?? "-",
    },
    {
      title: "面积（亩）",
      dataIndex: "area_mu",
      width: 120,
      render: (value: string | null) => value ?? "-",
    },
    { title: "土壤类型", dataIndex: "soil_type", width: 140, render: (value: string | null) => value ?? "-" },
    {
      title: "创建时间",
      dataIndex: "created_at",
      width: 180,
      render: (value: string) => dayjs(value).format("YYYY-MM-DD HH:mm"),
    },
    {
      title: "操作",
      width: 160,
      render: (_: unknown, record: Plot) => (
        <Space size="small">
          <Button
            type="text"
            size="small"
            icon={<Pencil size={14} />}
            onClick={() => openEdit(record)}
          >
            编辑
          </Button>
          <Button
            type="text"
            size="small"
            status="danger"
            icon={<Trash2 size={14} />}
            onClick={() => confirmDelete(record)}
          >
            删除
          </Button>
        </Space>
      ),
    },
  ];

  return (
    <div className={styles.page}>
      <Card>
        <div className={styles.toolbar}>
          <FilterField
            label="果园"
            active={farmFilter !== undefined && farmFilter !== ""}
            style={{ width: 200 }}
          >
            <Select
              allowClear
              placeholder="按果园筛选"
              options={farmOptions}
              value={farmFilter}
              onChange={(value) => {
                setPage(1);
                setFarmFilter(value);
              }}
            />
          </FilterField>
          <FilterField label="地块名称" active={keyword !== ""} style={{ width: 220 }}>
            <Input.Search
              allowClear
              placeholder="按地块名称搜索"
              onSearch={(value) => {
                setPage(1);
                setKeyword(value.trim());
              }}
            />
          </FilterField>
          <span className={styles.spacer} />
          <Button icon={<RefreshCw size={14} />} onClick={refresh}>
            刷新
          </Button>
          <Button type="primary" icon={<Plus size={14} />} onClick={openCreate}>
            新建地块
          </Button>
        </div>
      </Card>

      <Card>
        <Table
          rowKey="id"
          loading={loading}
          columns={columns}
          data={data?.list ?? []}
          pagination={{
            current: page,
            pageSize: PAGE_SIZE,
            total: data?.total ?? 0,
            showTotal: true,
            onChange: (nextPage) => setPage(nextPage),
          }}
        />
      </Card>

      <Modal
        title={editing ? "编辑地块" : "新建地块"}
        visible={modalOpen}
        onOk={handleSubmit}
        onCancel={() => setModalOpen(false)}
        confirmLoading={saving}
        okText="保存"
        unmountOnExit
      >
        <Form form={form} layout="vertical">
          <Form.Item
            field="farm_id"
            label="所属果园"
            rules={[{ required: true, message: "请选择所属果园" }]}
          >
            <Select
              placeholder="选择果园"
              options={farmOptions}
              disabled={editing !== null}
              showSearch
            />
          </Form.Item>
          <Form.Item
            field="name"
            label="地块名称"
            rules={[{ required: true, message: "请输入地块名称" }]}
          >
            <Input placeholder="如：北坡一号地" maxLength={64} />
          </Form.Item>
          <Form.Item field="area_mu" label="面积（亩）">
            <InputNumber min={0.01} precision={2} placeholder="如 8.25" style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item field="soil_type" label="土壤类型">
            <Input placeholder="如：沙壤土" maxLength={32} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}