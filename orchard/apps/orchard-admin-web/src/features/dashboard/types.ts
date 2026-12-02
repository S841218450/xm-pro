/** 后端 /api/health 的返回数据。 */
export interface HealthData {
  status: string;
  version: string;
  env: string;
  request_id: string;
}
