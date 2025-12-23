/**
 * useStatusWatch Hook
 *
 * 通过 WebSocket 监听 LSP 状态更新
 * 当 Lean 文件发生变化且 LSP 检测到错误/警告时，实时更新节点状态
 */

import { useEffect, useRef, useState } from "react";

const WS_BASE = "ws://127.0.0.1:8765";
const RECONNECT_DELAY = 3000; // 3秒后重连
const MAX_RECONNECT_ATTEMPTS = 5; // 最大重连次数

export type StatusWatchStatus = "connecting" | "connected" | "disconnected" | "error";

export interface StatusUpdate {
  nodeId: string;
  status: string;  // "proven" | "sorry" | "error"
  message: string;
}

export interface DiagnosticItem {
  startLine: number;
  startColumn: number;
  endLine: number;
  endColumn: number;
  message: string;
  severity: 'error' | 'warning' | 'info' | 'hint';
}

export interface DiagnosticsUpdate {
  filePath: string;
  diagnostics: DiagnosticItem[];
}

interface UseStatusWatchOptions {
  onStatusUpdate?: (update: StatusUpdate) => void;
  onDiagnosticsUpdate?: (update: DiagnosticsUpdate) => void;
  onLspStopped?: () => void;
}

interface UseStatusWatchResult {
  status: StatusWatchStatus;
  lastUpdate: StatusUpdate | null;
}

export function useStatusWatch(
  projectPath: string | null,
  options: UseStatusWatchOptions
): UseStatusWatchResult {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const reconnectAttemptsRef = useRef(0);
  const isConnectingRef = useRef(false);
  const [status, setStatus] = useState<StatusWatchStatus>("disconnected");
  const [lastUpdate, setLastUpdate] = useState<StatusUpdate | null>(null);

  // 保存最新的回调
  const onStatusUpdateRef = useRef(options.onStatusUpdate);
  onStatusUpdateRef.current = options.onStatusUpdate;
  const onDiagnosticsUpdateRef = useRef(options.onDiagnosticsUpdate);
  onDiagnosticsUpdateRef.current = options.onDiagnosticsUpdate;
  const onLspStoppedRef = useRef(options.onLspStopped);
  onLspStoppedRef.current = options.onLspStopped;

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
      const wsUrl = `${WS_BASE}/ws/status?path=${encodedPath}`;
      const ws = new WebSocket(wsUrl);

      ws.onopen = () => {
        console.log("[StatusWatch] Connected");
        isConnectingRef.current = false;
        reconnectAttemptsRef.current = 0; // 重置重连计数
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);

          if (data.type === "connected") {
            setStatus("connected");
            console.log("[StatusWatch] Watching status for:", data.path);
          } else if (data.type === "status_update") {
            // 收到状态更新
            const update: StatusUpdate = {
              nodeId: data.nodeId,
              status: data.status,
              message: data.message,
            };
            console.log("[StatusWatch] Status update:", update.nodeId, "->", update.status);
            setLastUpdate(update);
            onStatusUpdateRef.current?.(update);
          } else if (data.type === "diagnostics_update") {
            // 收到诊断更新
            const severityMap: Record<number, 'error' | 'warning' | 'info' | 'hint'> = {
              1: 'error',
              2: 'warning',
              3: 'info',
              4: 'hint',
            };
            const update: DiagnosticsUpdate = {
              filePath: data.filePath,
              diagnostics: (data.diagnostics || []).map((d: {
                startLine: number;
                startColumn: number;
                endLine: number;
                endColumn: number;
                message: string;
                severity: number | 'error' | 'warning' | 'info' | 'hint';
              }) => ({
                startLine: d.startLine,
                startColumn: d.startColumn,
                endLine: d.endLine,
                endColumn: d.endColumn,
                message: d.message,
                severity: typeof d.severity === 'number' ? severityMap[d.severity] || 'error' : d.severity,
              })),
            };
            console.log("[StatusWatch] Diagnostics update:", update.filePath, update.diagnostics.length, "items");
            onDiagnosticsUpdateRef.current?.(update);
          } else if (data.type === "lsp_stopped") {
            // LSP 停止，通知前端清空状态
            console.log("[StatusWatch] LSP stopped, clearing all state");
            onLspStoppedRef.current?.();
          } else if (data.type === "error") {
            console.error("[StatusWatch] Server error:", data.message);
            setStatus("error");
          }
        } catch (e) {
          console.error("[StatusWatch] Parse error:", e);
        }
      };

      ws.onclose = () => {
        console.log("[StatusWatch] Disconnected");
        setStatus("disconnected");
        isConnectingRef.current = false;
        wsRef.current = null;

        // 自动重连（带退避策略）
        if (reconnectAttemptsRef.current < MAX_RECONNECT_ATTEMPTS) {
          const delay = RECONNECT_DELAY * Math.pow(1.5, reconnectAttemptsRef.current);
          reconnectAttemptsRef.current++;
          console.log(`[StatusWatch] Reconnecting in ${delay}ms (attempt ${reconnectAttemptsRef.current}/${MAX_RECONNECT_ATTEMPTS})...`);
          reconnectTimeoutRef.current = setTimeout(connect, delay);
        } else {
          console.warn("[StatusWatch] Max reconnect attempts reached");
          setStatus("error");
        }
      };

      ws.onerror = (error) => {
        console.error("[StatusWatch] Error:", error);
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

  return { status, lastUpdate };
}
