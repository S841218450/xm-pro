import { get } from "@/lib/request";

import type { HealthData } from "./types";

export function fetchHealth(): Promise<HealthData> {
  return get<HealthData>("/health");
}
