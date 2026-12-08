import type { EChartsOption } from "echarts";

import type { HitRatePoint, SourceToday, TrendPoint } from "./mock";

const GREEN = "#00b42a";
const DEEP = "#0c3b1e";
const RED = "#f53f3f";
const LINE = "#e5e8e0";
const MUTED = "#86909c";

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
      textStyle: { color: "#4e5969", fontSize: 11 },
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
              { offset: 0, color: "rgba(0,180,42,.16)" },
              { offset: 1, color: "rgba(0,180,42,0)" },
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
        lineStyle: { color: DEEP, width: 2, type: "dashed" },
      },
    ],
  };
}

/** 解析命中率：绿色折线 + 80% 阈值虚线；跌破阈值的点标红（源改版信号）。 */
export function buildHitRateOption(data: HitRatePoint[]): EChartsOption {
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
        name: "解析命中率",
        type: "line",
        data: data.map((d) => ({
          value: d.rate,
          itemStyle: { color: d.rate < 80 ? RED : GREEN },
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
            formatter: "阈值 80%",
            color: "#c22b2b",
            fontSize: 10,
            position: "insideEndTop",
          },
          data: [{ yAxis: 80 }],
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
      axisLabel: { color: "#4e5969", fontSize: 11 },
    },
    series: [
      {
        name: "今日新增",
        type: "bar",
        data: data.map((d) => ({
          value: d.count,
          itemStyle: {
            color: d.count === 0 ? "#c9cdd4" : GREEN,
            borderRadius: 4,
          },
          label: { show: true, position: "right", color: MUTED, fontSize: 10 },
        })),
        barWidth: 10,
      },
    ],
  };
}
