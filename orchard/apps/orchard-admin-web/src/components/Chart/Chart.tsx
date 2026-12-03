import * as echarts from "echarts";
import { useEffect, useRef } from "react";

import type { EChartsOption } from "echarts";

interface ChartProps {
  option: EChartsOption;
  height?: number;
  className?: string;
}

/** ECharts 薄封装：仅接受纯函数产出的 option（apps/orchard-admin-web/AGENTS.md 规则 6）。 */
export function Chart({ option, height = 300, className }: ChartProps) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!ref.current) {
      return;
    }
    const chart = echarts.init(ref.current);
    chart.setOption(option);
    const onResize = () => chart.resize();
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      chart.dispose();
    };
  }, [option]);

  return <div ref={ref} className={className} style={{ width: "100%", height }} />;
}
