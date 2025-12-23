/**
 * useLSP Hook
 *
 * 管理 LSP (Language Server Protocol) 生命周期
 * - 自动在项目加载后启动 LSP
 * - 提供手动启动/停止控制
 * - 跟踪 LSP 运行状态
 */

import { useState, useCallback, useEffect, useRef } from "react";
import { startLSP, stopLSP, getLSPStatus, type LSPStatus } from "@/lib/api";

export type LSPState = "stopped" | "starting" | "running" | "stopping" | "error";

export interface UseLSPOptions {
  /** 是否在项目加载后自动启动 LSP */
  autoStart?: boolean;
  /** 项目是否已加载完成 */
  projectLoaded?: boolean;
}

export interface UseLSPResult {
  /** 当前 LSP 状态 */
  state: LSPState;
  /** 是否正在运行 */
  isRunning: boolean;
  /** 错误信息 */
  error: string | null;
  /** 启动 LSP */
  start: () => Promise<void>;
  /** 停止 LSP */
  stop: () => Promise<void>;
  /** 切换 LSP 状态 */
  toggle: () => Promise<void>;
}

export function useLSP(
  projectPath: string | null,
  options: UseLSPOptions = {}
): UseLSPResult {
  const { autoStart = false, projectLoaded = false } = options;  // 默认不自动启动

  const [state, setState] = useState<LSPState>("stopped");
  const [error, setError] = useState<string | null>(null);
  const startedRef = useRef(false);

  // 启动 LSP
  const start = useCallback(async () => {
    if (!projectPath || state === "starting" || state === "running") return;

    setState("starting");
    setError(null);

    try {
      await startLSP(projectPath);
      setState("running");
      console.log("[useLSP] LSP started for:", projectPath);
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to start LSP";
      setError(message);
      setState("error");
      console.error("[useLSP] Failed to start LSP:", err);
    }
  }, [projectPath, state]);

  // 停止 LSP
  const stop = useCallback(async () => {
    if (!projectPath || state === "stopping" || state === "stopped") return;

    setState("stopping");
    setError(null);

    try {
      await stopLSP(projectPath);
      setState("stopped");
      console.log("[useLSP] LSP stopped for:", projectPath);
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to stop LSP";
      setError(message);
      setState("error");
      console.error("[useLSP] Failed to stop LSP:", err);
    }
  }, [projectPath, state]);

  // 切换状态
  const toggle = useCallback(async () => {
    if (state === "running") {
      await stop();
    } else if (state === "stopped" || state === "error") {
      await start();
    }
  }, [state, start, stop]);

  // 检查初始状态
  useEffect(() => {
    if (!projectPath) {
      setState("stopped");
      return;
    }

    // 检查 LSP 是否已在运行
    getLSPStatus(projectPath)
      .then((status) => {
        if (status.running) {
          setState("running");
          startedRef.current = true;
        }
      })
      .catch(() => {
        // 忽略错误
      });
  }, [projectPath]);

  // 自动启动 LSP（当项目加载完成后）
  useEffect(() => {
    if (!autoStart || !projectLoaded || !projectPath || startedRef.current) {
      return;
    }

    // 稍微延迟启动，确保项目完全加载
    const timer = setTimeout(() => {
      if (state === "stopped") {
        startedRef.current = true;
        start();
      }
    }, 500);

    return () => clearTimeout(timer);
  }, [autoStart, projectLoaded, projectPath, state, start]);

  // 清理：组件卸载时不停止 LSP（让后端管理生命周期）

  return {
    state,
    isRunning: state === "running",
    error,
    start,
    stop,
    toggle,
  };
}
