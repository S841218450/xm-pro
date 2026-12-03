import type { EChartsOption } from "echarts";

import type { PricePoint, PlotYield } from "@/features/workbench/mock";

const GREEN = "#00B42A";
const AMBER = "#F7BA1E";
const TEXT_MUTED = "#86909C";
const LINE = "#E5E8E0";

/** 价格趋势主图：产地价（实线+渐变面）与全国均价（虚线）。 */
export function buildPriceTrendOption(data: PricePoint[]): EChartsOption {
  return {
    grid: { left: 48, right: 24, top: 32, bottom: 32 },
    tooltip: { trigger: "axis" },
    legend: {
      data: ["烟台产地价", "全国均价"],
      right: 0,
      top: 0,
      icon: "rect",
      itemWidth: 14,
      itemHeight: 3,
      textStyle: { color: "#4E5969", fontSize: 12 },
    },
    xAxis: {
      type: "category",
      data: data.map((d) => d.date),
      axisLine: { lineStyle: { color: LINE } },
      axisTick: { show: false },
      axisLabel: { color: TEXT_MUTED, fontSize: 10 },
    },
    yAxis: {
      type: "value",
      min: 4.2,
      max: 5.2,
      splitLine: { lineStyle: { color: LINE } },
      axisLabel: { color: TEXT_MUTED, fontSize: 10 },
    },
    series: [
      {
        name: "烟台产地价",
        type: "line",
        data: data.map((d) => d.local),
        smooth: true,
        symbol: "circle",
        symbolSize: 6,
        lineStyle: { color: GREEN, width: 2.5 },
        itemStyle: { color: GREEN, borderColor: "#fff", borderWidth: 2 },
        areaStyle: {
          color: {
            type: "linear",
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: "rgba(0,180,42,.18)" },
              { offset: 1, color: "rgba(0,180,42,0)" },
            ],
          },
        },
      },
      {
        name: "全国均价",
        type: "line",
        data: data.map((d) => d.national),
        smooth: true,
        symbol: "none",
        lineStyle: { color: AMBER, width: 2, type: "dashed" },
      },
    ],
  };
}

/** 30 日涨跌幅 sparkline。 */
export function buildSparkOption(values: number[], color: string): EChartsOption {
  return {
    grid: { left: 0, right: 0, top: 2, bottom: 2 },
    xAxis: { type: "category", show: false, data: values.map((_, i) => String(i)) },
    yAxis: { type: "value", show: false },
    series: [
      {
        type: "line",
        data: values,
        smooth: true,
        symbol: "none",
        lineStyle: { color, width: 2 },
      },
    ],
  };
}

/** 地块产量对比：已采收（绿）+ 预估剩余（浅绿）堆叠柱。 */
export function buildPlotYieldOption(data: PlotYield[]): EChartsOption {
  return {
    grid: { left: 40, right: 16, top: 24, bottom: 32 },
    tooltip: { trigger: "axis" },
    legend: {
      data: ["已采收", "预估剩余"],
      right: 0,
      top: 0,
      itemWidth: 10,
      itemHeight: 10,
      textStyle: { color: "#4E5969", fontSize: 11 },
    },
    xAxis: {
      type: "category",
      data: data.map((d) => d.plot),
      axisLine: { lineStyle: { color: LINE } },
      axisTick: { show: false },
      axisLabel: { color: "#4E5969", fontSize: 11 },
    },
    yAxis: {
      type: "value",
      splitLine: { lineStyle: { color: LINE } },
      axisLabel: { color: TEXT_MUTED, fontSize: 10 },
    },
    series: [
      {
        name: "已采收",
        type: "bar",
        data: data.map((d) => d.harvested),
        barWidth: 30,
        itemStyle: { color: GREEN, borderRadius: [5, 5, 0, 0] },
        stack: "total",
      },
      {
        name: "预估剩余",
        type: "bar",
        data: data.map((d) => d.estimated),
        barWidth: 30,
        itemStyle: { color: "#C9EED2", borderRadius: [0, 0, 5, 5] },
        stack: "total",
      },
    ],
  };
}
