import { useRequest } from "ahooks";
import { useRef, useState } from "react";

import { getRunDetail, getRunProgress } from "./services";
import type { RunDetailOut } from "./types";

const LIVE_POLL_MS = 2000;

function isLive(status: string): boolean {
  return status === "pending" || status === "running";
}

/** C8：首拉全量详情 → 运行中 2s 轻量 progress（after_seq 增量事件）→ 终态再拉全量。 */
export function useRunLive(runId: string | null) {
  const [detail, setDetail] = useState<RunDetailOut | null>(null);
  const [live, setLive] = useState(false);
  const seqRef = useRef(0);

  const { loading } = useRequest(() => getRunDetail(runId ?? ""), {
    ready: Boolean(runId),
    refreshDeps: [runId],
    onSuccess: (res) => {
      if (res.id !== runId) return;
      setDetail(res);
      seqRef.current = res.events.reduce((max, event) => Math.max(max, event.seq), 0);
      setLive(isLive(res.status));
    },
  });

  useRequest(() => getRunProgress(runId ?? "", seqRef.current), {
    ready: Boolean(runId) && live,
    refreshDeps: [runId, live],
    pollingInterval: live ? LIVE_POLL_MS : undefined,
    pollingWhenHidden: false,
    onSuccess: (res) => {
      seqRef.current = Math.max(seqRef.current, res.last_seq);
      setDetail((prev) => {
        if (!prev) return prev;
        const known = new Set(prev.events.map((event) => event.seq));
        return {
          ...prev,
          status: res.status,
          attempts: res.attempts,
          finished_at: res.finished_at,
          stats: res.stats,
          events: [...prev.events, ...res.events.filter((event) => !known.has(event.seq))],
        };
      });
      const stillLive = isLive(res.status);
      setLive(stillLive);
      if (!stillLive && runId) {
        // 终态才拉一次全量详情，补全 progress 不携带的字段
        void getRunDetail(runId).then(setDetail).catch(() => undefined);
      }
    },
  });

  return { detail, live, loading };
}
