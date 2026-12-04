/** localStorage 薄封装：字符串原样存取；对象/数组自动 JSON 序列化与反序列化。 */

function isJsonLike(raw: string): boolean {
  return raw.startsWith("{") || raw.startsWith("[");
}

export const storage = {
  /** 读取：JSON 形态（首字符 { 或 [）自动反序列化，其余原样返回；键不存在返回 null。 */
  get<T>(key: string): T | null {
    const raw = localStorage.getItem(key);
    if (raw === null) return null;
    if (isJsonLike(raw)) {
      try {
        return JSON.parse(raw) as T;
      } catch {
        return null;
      }
    }
    return raw as T;
  },

  /** 写入：字符串原样存储，其余值 JSON.stringify。 */
  set(key: string, value: unknown): void {
    localStorage.setItem(key, typeof value === "string" ? value : JSON.stringify(value));
  },

  remove(key: string): void {
    localStorage.removeItem(key);
  },
};
