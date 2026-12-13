import styles from "./ui.module.scss";

export interface SegmentOption<V extends string = string> {
  label: string;
  value: V;
}

/**
 * 分段控件（SegmentControl）：方案七漏斗时间窗的标准控件，
 * 自建胶囊轨道（Arco Radio.Group 的 button 形态无法经 token 达成该观感）。
 */
export function SegmentControl<V extends string = string>({
  options,
  value,
  onChange,
  className,
}: {
  options: readonly SegmentOption<V>[];
  value: V;
  onChange: (value: V) => void;
  className?: string;
}) {
  return (
    <div className={className ? `${styles.seg} ${className}` : styles.seg} role="group">
      {options.map((opt) => (
        <button
          key={opt.value}
          type="button"
          className={opt.value === value ? `${styles.segBtn} ${styles.segOn}` : styles.segBtn}
          aria-pressed={opt.value === value}
          onClick={() => onChange(opt.value)}
        >
          {opt.label}
        </button>
      ))}
    </div>
  );
}
