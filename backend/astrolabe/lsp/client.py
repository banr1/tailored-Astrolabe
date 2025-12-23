"""
Lean LSP Client

与 Lean 4 LSP 服务器通信（通过 lake serve）
"""

import asyncio
import json
from typing import Callable, Optional, Any
from pathlib import Path
from dataclasses import dataclass, field

from .protocol import (
    LSPRequest,
    LSPNotification,
    Diagnostic,
    encode_message,
    decode_message,
)
from .diagnostic import find_theorem_above, parse_diagnostic_status, get_module_name, make_full_name, find_all_theorems


@dataclass
class DiagnosticEvent:
    """诊断事件"""
    file_path: str
    diagnostics: list[Diagnostic]


DiagnosticCallback = Callable[[str, str, str], None]  # (node_id, status, message)
RawDiagnosticsCallback = Callable[[str, list[Diagnostic]], None]  # (file_path, diagnostics)


class LeanLSPClient:
    """
    Lean 4 LSP 客户端

    通过 lake serve 启动 LSP 服务器，接收诊断信息
    """

    def __init__(self):
        self._process: Optional[asyncio.subprocess.Process] = None
        self._project_path: Optional[str] = None
        self._request_id = 0
        self._pending_requests: dict[int, asyncio.Future] = {}
        self._read_task: Optional[asyncio.Task] = None
        self._buffer = b""
        self._file_contents: dict[str, list[str]] = {}  # 文件内容缓存
        self._file_theorems: dict[str, list[str]] = {}  # 文件中的定理名缓存
        self._diagnostics_callback: Optional[DiagnosticCallback] = None
        self._raw_diagnostics_callback: Optional[RawDiagnosticsCallback] = None
        self._running = False

    @property
    def on_diagnostics(self) -> Optional[DiagnosticCallback]:
        """诊断回调"""
        return self._diagnostics_callback

    @on_diagnostics.setter
    def on_diagnostics(self, callback: DiagnosticCallback):
        """设置诊断回调"""
        self._diagnostics_callback = callback

    @property
    def on_raw_diagnostics(self) -> Optional[RawDiagnosticsCallback]:
        """原始诊断回调（完整诊断列表）"""
        return self._raw_diagnostics_callback

    @on_raw_diagnostics.setter
    def on_raw_diagnostics(self, callback: RawDiagnosticsCallback):
        """设置原始诊断回调"""
        self._raw_diagnostics_callback = callback

    async def start(self, project_path: str) -> bool:
        """
        启动 LSP 服务器

        Args:
            project_path: Lean 项目路径

        Returns:
            是否启动成功
        """
        if self._running:
            print("[LSP] Already running")
            return True

        self._project_path = project_path

        try:
            # 启动 lake serve
            self._process = await asyncio.create_subprocess_exec(
                "lake", "serve",
                cwd=project_path,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            self._running = True
            self._read_task = asyncio.create_task(self._read_loop())

            # 发送 initialize 请求
            await self._initialize()

            print(f"[LSP] Started for {project_path}")
            return True

        except Exception as e:
            print(f"[LSP] Failed to start: {e}")
            return False

    async def stop(self):
        """停止 LSP 服务器"""
        self._running = False

        if self._read_task:
            self._read_task.cancel()
            try:
                await self._read_task
            except asyncio.CancelledError:
                pass
            self._read_task = None

        if self._process:
            self._process.terminate()
            try:
                await asyncio.wait_for(self._process.wait(), timeout=5.0)
            except asyncio.TimeoutError:
                self._process.kill()
            self._process = None

        self._pending_requests.clear()
        self._file_contents.clear()
        self._file_theorems.clear()
        print("[LSP] Stopped")

    async def send_did_open(self, file_path: str):
        """
        发送 textDocument/didOpen 通知

        Args:
            file_path: 文件路径
        """
        if not self._running or not self._process:
            return

        # 读取文件内容
        try:
            content = Path(file_path).read_text(encoding="utf-8")
        except Exception as e:
            print(f"[LSP] Failed to read {file_path}: {e}")
            return

        # 缓存文件内容（用于诊断解析）
        lines = content.splitlines()
        self._file_contents[file_path] = lines

        # 解析并缓存文件中的所有定理名
        theorems = find_all_theorems(lines)
        self._file_theorems[file_path] = theorems

        # 发送通知
        notification = LSPNotification(
            method="textDocument/didOpen",
            params={
                "textDocument": {
                    "uri": f"file://{file_path}",
                    "languageId": "lean4",
                    "version": 1,
                    "text": content,
                }
            }
        )

        await self._send(notification.to_json())
        print(f"[LSP] Opened {Path(file_path).name}")

    async def send_did_change(self, file_path: str, content: str):
        """
        发送 textDocument/didChange 通知

        Args:
            file_path: 文件路径
            content: 新的文件内容
        """
        if not self._running or not self._process:
            return

        # 更新缓存
        self._file_contents[file_path] = content.splitlines()

        # 发送通知
        notification = LSPNotification(
            method="textDocument/didChange",
            params={
                "textDocument": {
                    "uri": f"file://{file_path}",
                    "version": 2,  # TODO: 维护版本号
                },
                "contentChanges": [{"text": content}],
            }
        )

        await self._send(notification.to_json())

    async def send_did_save(self, file_path: str):
        """
        发送 textDocument/didSave 通知

        Args:
            file_path: 文件路径
        """
        if not self._running or not self._process:
            return

        notification = LSPNotification(
            method="textDocument/didSave",
            params={
                "textDocument": {
                    "uri": f"file://{file_path}",
                },
            }
        )

        await self._send(notification.to_json())
        print(f"[LSP] Saved {Path(file_path).name}")

    async def _initialize(self):
        """发送 initialize 请求"""
        response = await self._send_request(
            "initialize",
            {
                "processId": None,
                "capabilities": {
                    "textDocument": {
                        "synchronization": {
                            "dynamicRegistration": False,
                            "willSave": False,
                            "willSaveWaitUntil": False,
                            "didSave": True,
                        },
                        "publishDiagnostics": {
                            "relatedInformation": True,
                        },
                    },
                },
                "rootUri": f"file://{self._project_path}",
            }
        )

        if response:
            # 发送 initialized 通知
            notification = LSPNotification(method="initialized", params={})
            await self._send(notification.to_json())
            print("[LSP] Initialized")

    async def _send_request(self, method: str, params: dict) -> Optional[dict]:
        """发送请求并等待响应"""
        if not self._running or not self._process:
            return None

        self._request_id += 1
        request_id = self._request_id

        request = LSPRequest(id=request_id, method=method, params=params)
        future: asyncio.Future = asyncio.get_event_loop().create_future()
        self._pending_requests[request_id] = future

        await self._send(request.to_json())

        try:
            result = await asyncio.wait_for(future, timeout=30.0)
            return result
        except asyncio.TimeoutError:
            print(f"[LSP] Request {method} timed out")
            self._pending_requests.pop(request_id, None)
            return None

    async def _send(self, content: str):
        """发送消息到 LSP 服务器"""
        if self._process and self._process.stdin:
            data = encode_message(content)
            self._process.stdin.write(data)
            await self._process.stdin.drain()

    async def _read_loop(self):
        """读取 LSP 服务器输出"""
        if not self._process or not self._process.stdout:
            return

        try:
            while self._running:
                chunk = await self._process.stdout.read(4096)
                if not chunk:
                    break

                self._buffer += chunk

                # 解析消息
                while True:
                    message, self._buffer = decode_message(self._buffer)
                    if message is None:
                        break

                    await self._handle_message(message)

        except asyncio.CancelledError:
            pass
        except Exception as e:
            print(f"[LSP] Read error: {e}")

    async def _handle_message(self, message: dict):
        """处理收到的消息"""
        if "id" in message and message["id"] in self._pending_requests:
            # 响应
            future = self._pending_requests.pop(message["id"])
            if "error" in message:
                future.set_exception(Exception(message["error"].get("message", "Unknown error")))
            else:
                future.set_result(message.get("result"))

        elif "method" in message:
            # 通知
            method = message["method"]

            if method == "textDocument/publishDiagnostics":
                await self._handle_diagnostics(message.get("params", {}))

    async def _handle_diagnostics(self, params: dict):
        """处理诊断通知"""
        uri = params.get("uri", "")
        if not uri.startswith("file://"):
            return

        file_path = uri[7:]  # 移除 file://
        diagnostics_data = params.get("diagnostics", [])

        # 解析诊断
        diagnostics = [Diagnostic.from_dict(d) for d in diagnostics_data]

        # 调用原始诊断回调（用于前端显示）
        if self._raw_diagnostics_callback:
            self._raw_diagnostics_callback(file_path, diagnostics)

        # 获取模块名
        module_name = get_module_name(file_path, self._project_path or "")

        # 如果没有诊断，说明文件没有错误，标记所有定理为 proven
        if not diagnostics:
            theorems = self._file_theorems.get(file_path, [])
            for theorem_name in theorems:
                node_id = make_full_name(module_name, theorem_name)
                if self._diagnostics_callback:
                    self._diagnostics_callback(node_id, "proven", "No errors")
                print(f"[LSP] Restored: {node_id} -> proven")
            return

        # 获取文件内容
        lines = self._file_contents.get(file_path, [])
        if not lines:
            # 尝试读取文件
            try:
                lines = Path(file_path).read_text(encoding="utf-8").splitlines()
                self._file_contents[file_path] = lines
            except Exception:
                return

        # 处理每个诊断
        for diag in diagnostics:
            # 找到所属的定理
            theorem_name = find_theorem_above(lines, diag.range_start_line)
            if not theorem_name:
                continue

            # 解析状态
            status = parse_diagnostic_status(diag.message)

            # 构造完整 ID
            node_id = make_full_name(module_name, theorem_name)

            # 调用回调
            if self._diagnostics_callback:
                self._diagnostics_callback(node_id, status, diag.message)

            print(f"[LSP] Diagnostic: {node_id} -> {status}")
