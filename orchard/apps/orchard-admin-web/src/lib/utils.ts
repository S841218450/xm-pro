import dayjs from "dayjs";

/** 统一时间展示：后端传 ISO 8601（UTC），前端转本地展示。 */
export function formatDateTime(value?: string | number | Date | null): string {
  if (value === null || value === undefined || value === "") {
    return "-";
  }
  return dayjs(value).format("YYYY-MM-DD HH:mm");
}

/** 简单类名拼接。 */
export function classNames(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(" ");
}
