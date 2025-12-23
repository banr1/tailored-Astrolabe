/**
 * useFileWatch Hook
 *
 * 通过 WebSocket 监听项目文件变化
 * - .ilean 文件变化：触发 onRefresh（重新加载项目）
 * - meta.json 变化：触发 onMetaRefresh（只刷新 meta 数据）
 */

import { useEffect, useRef, useState } from "react";

const WS_BASE = "ws://127.0.0.1:8765";
const RECONNECT_DELAY = 3000; // 3秒后重连
const MAX_RECONNECT_ATTEMPTS = 5; // 最大重连次数

export type WatchStatus = "connecting" | "connected" | "disconnected" | "error";

interface UseFileWatchOptions {
  onRefresh?: () => void;
  onMetaRefresh?: () => void;
}

interface UseFileWatchResult {
  status: WatchStatus;
  lastChangedFiles: string[];
}

export function useFileWatch(
  projectPath: string | null,
  options: UseFileWatchOptions | (() => void) // 支持旧版单回调或新版对象
): UseFileWatchResult {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const reconnectAttemptsRef = useRef(0);
  const isConnectingRef = useRef(false);
  const [status, setStatus] = useState<WatchStatus>("disconnected");
  const [lastChangedFiles, setLastChangedFiles] = useState<string[]>([]);

  // 兼容旧版 API：如果 options 是函数，转换为对象
  const normalizedOptions = typeof options === "function" ? { onRefresh: options } : options;

  // 保存最新的回调
  const onRefreshRef = useRef(normalizedOptions.onRefresh);
  const onMetaRefreshRef = useRef(normalizedOptions.onMetaRefresh);
  onRefreshRef.current = normalizedOptions.onRefresh;
  onMetaRefreshRef.current = normalizedOptions.onMetaRefresh;

  // 连接 WebSocket
  useEffect(() => {
    if (!projectPath) {
      setStatus("disconnected");
      return;
    }

    // 防止重复连接
    if (isConnectingRef.current || wsRef.current?.readyState === WebSocket.OPEN) {
      return;
    }

    const connect = () => {
      // 防止并发连接
      if (isConnectingRef.current) return;
      isConnectingRef.current = true;

      // 清理旧连接
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }

      setStatus("connecting");

      const encodedPath = encodeURIComponent(projectPath);
      const wsUrl = `${WS_BASE}/ws/watch?path=${encodedPath}`;
      const ws = new WebSocket(wsUrl);

      ws.onopen = () => {
        console.log("[FileWatch] Connected");
        isConnectingRef.current = false;
        reconnectAttemptsRef.current = 0; // 重置重连计数
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);

          if (data.type === "connected") {
            setStatus("connected");
            console.log("[FileWatch] Watching:", data.path);
          } else if (data.type === "refresh") {
            // .ilean 文件变化
            console.log("[FileWatch] Files changed (ilean):", data.files);
            setLastChangedFiles(data.files);
            onRefreshRef.current?.();
          } else if (data.type === "meta_refresh") {
            // meta.json 变化
            console.log("[FileWatch] Meta changed:", data.files);
            setLastChangedFiles(data.files);
            onMetaRefreshRef.current?.();
          } else if (data.type === "error") {
            console.error("[FileWatch] Server error:", data.message);
            setStatus("error");
          }
        } catch (e) {
          console.error("[FileWatch] Parse error:", e);
        }
      };

      ws.onclose = () => {
        console.log("[FileWatch] Disconnected");
        setStatus("disconnected");
        isConnectingRef.current = false;
        wsRef.current = null;

        // 自动重连（带退避策略）
        if (reconnectAttemptsRef.current < MAX_RECONNECT_ATTEMPTS) {
          const delay = RECONNECT_DELAY * Math.pow(1.5, reconnectAttemptsRef.current);
          reconnectAttemptsRef.current++;
          console.log(`[FileWatch] Reconnecting in ${delay}ms (attempt ${reconnectAttemptsRef.current}/${MAX_RECONNECT_ATTEMPTS})...`);
          reconnectTimeoutRef.current = setTimeout(connect, delay);
        } else {
          console.warn("[FileWatch] Max reconnect attempts reached");
          setStatus("error");
        }
      };

      ws.onerror = (error) => {
        console.error("[FileWatch] Error:", error);
        setStatus("error");
        isConnectingRef.current = false;
      };

      wsRef.current = ws;
    };

    connect();

    // 清理
    return () => {
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
        reconnectTimeoutRef.current = null;
      }
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
      isConnectingRef.current = false;
      reconnectAttemptsRef.current = 0;
    };
  }, [projectPath]); // 只依赖 projectPath

  return { status, lastChangedFiles };
}
