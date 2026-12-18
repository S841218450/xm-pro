/** 公共媒体：上传用途与资产视图（对应 /api/media/*，与后端 policies.py 同源）。 */

export const MEDIA_POLICIES = [
  "task_photo",
  "scouting_photo",
  "import_file",
  "avatar",
] as const;

export type MediaPolicy = (typeof MEDIA_POLICIES)[number];

export interface MediaAsset {
  id: string;
  kind: string;
  content_type: string;
  size_bytes: number;
  url: string;
  status: "temp" | "bound";
  ref_type: string | null;
  ref_id: string | null;
  expires_at: string | null;
  created_at: string;
}

export interface MediaUploadItem {
  asset: MediaAsset | null;
  error_code: number | null;
  error_msg: string | null;
}

export interface MediaUploadResult {
  items: MediaUploadItem[];
}

export const MEDIA_STATUS_TEXT: Record<string, string> = {
  temp: "待使用",
  bound: "已使用",
};
