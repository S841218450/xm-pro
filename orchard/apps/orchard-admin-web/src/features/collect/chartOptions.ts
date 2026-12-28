import type { EChartsOption } from "echarts";

import type { HitRatePoint, SourceToday, TrendPoint } from "./mock";

const GREEN = "#176a43"; // 墨叶绿主序列
const RAW_LINE = "#c6cfc7"; // 原始候选（虚线弱化）
const RED = "#c0492e"; // 陶土红（异常语义）
const LINE = "#ecebe3";
const MUTED = "#9aa49d";
const TEXT_2 = "#68746c";

/** 近 7 日采集量趋势：清洗入库量（实线+渐变面）与原始采集量（虚线）。 */
export function buildCollectTrendOption(data: TrendPoint[]): EChartsOption {
  return {
    grid: { left: 40, right: 16, top: 30, bottom: 26 },
    tooltip: { trigger: "axis" },
    legend: {
      data: ["清洗入库量", "原始采集量"],
      right: 0,
      top: 0,
      icon: "rect",
      itemWidth: 14,
      itemHeight: 3,
      textStyle: { color: TEXT_2, fontSize: 11 },
    },
    xAxis: {
      type: "category",
      data: data.map((d) => d.date),
      axisLine: { lineStyle: { color: LINE } },
      axisTick: { show: false },
      axisLabel: { color: MUTED, fontSize: 10 },
    },
    yAxis: {
      type: "value",
      splitLine: { lineStyle: { color: LINE } },
      axisLabel: { color: MUTED, fontSize: 10 },
    },
    series: [
      {
        name: "清洗入库量",
        type: "line",
        data: data.map((d) => d.cleaned),
        smooth: true,
        symbol: "circle",
        symbolSize: 5,
        lineStyle: { color: GREEN, width: 2.5 },
        itemStyle: { color: GREEN, borderColor: "#fff", borderWidth: 1.5 },
        areaStyle: {
          color: {
            type: "linear",
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: "rgba(23,106,67,.16)" },
              { offset: 1, color: "rgba(23,106,67,0)" },
            ],
          },
        },
      },
      {
        name: "原始采集量",
        type: "line",
        data: data.map((d) => d.raw),
        smooth: true,
        symbol: "none",
        itemStyle: { color: RAW_LINE },
        lineStyle: { color: RAW_LINE, width: 1.8, type: "dashed" },
      },
    ],
  };
}

/** 成功率/命中率：绿色折线 + 阈值虚线；跌破阈值的点标红（源改版或失败信号）。 */
export function buildHitRateOption(
  data: HitRatePoint[],
  seriesName = "解析命中率",
  threshold = 80,
): EChartsOption {
  return {
    grid: { left: 32, right: 12, top: 26, bottom: 24 },
    tooltip: { trigger: "axis" },
    xAxis: {
      type: "category",
      data: data.map((d) => d.date),
      axisLine: { lineStyle: { color: LINE } },
      axisTick: { show: false },
      axisLabel: { color: MUTED, fontSize: 9, interval: 0 },
    },
    yAxis: {
      type: "value",
      min: 0,
      max: 100,
      splitLine: { lineStyle: { color: LINE } },
      axisLabel: { color: MUTED, fontSize: 9, formatter: "{value}%" },
    },
    series: [
      {
        name: seriesName,
        type: "line",
        data: data.map((d) => ({
          value: d.rate,
          itemStyle: { color: d.rate < threshold ? RED : GREEN },
        })),
        smooth: true,
        symbol: "circle",
        symbolSize: 5,
        lineStyle: { color: GREEN, width: 2 },
        markLine: {
          silent: true,
          symbol: "none",
          lineStyle: { color: RED, type: "dashed" },
          label: {
            formatter: `阈值 ${threshold}%`,
            color: RED,
            fontSize: 10,
            position: "insideEndTop",
          },
          data: [{ yAxis: threshold }],
        },
      },
    ],
  };
}

/** 今日各源产量：横向条形，0 产量源灰条提示异常。 */
export function buildSourceBarOption(data: SourceToday[]): EChartsOption {
  return {
    grid: { left: 52, right: 36, top: 6, bottom: 6 },
    tooltip: { trigger: "item" },
    xAxis: { type: "value", show: false },
    yAxis: {
      type: "category",
      inverse: true,
      data: data.map((d) => d.name),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: TEXT_2, fontSize: 11 },
    },
    series: [
      {
        name: "今日新增",
        type: "bar",
        data: data.map((d) => ({
          value: d.count,
          itemStyle: {
            color: d.count === 0 ? "#d8d9d3" : GREEN,
            borderRadius: 6,
          },
          label: { show: true, position: "right", color: TEXT_2, fontSize: 10 },
        })),
        barWidth: 12,
      },
    ],
  };
}
