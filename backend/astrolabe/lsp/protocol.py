"""
LSP Protocol

JSON-RPC 2.0 协议处理
"""

import json
from typing import Any, Optional
from dataclasses import dataclass, field


@dataclass
class LSPRequest:
    """LSP 请求"""
    id: int
    method: str
    params: Optional[dict] = None
    jsonrpc: str = "2.0"

    def to_json(self) -> str:
        data = {
            "jsonrpc": self.jsonrpc,
            "id": self.id,
            "method": self.method,
        }
        if self.params is not None:
            data["params"] = self.params
        return json.dumps(data)


@dataclass
class LSPNotification:
    """LSP 通知（无 id）"""
    method: str
    params: Optional[dict] = None
    jsonrpc: str = "2.0"

    def to_json(self) -> str:
        data = {
            "jsonrpc": self.jsonrpc,
            "method": self.method,
        }
        if self.params is not None:
            data["params"] = self.params
        return json.dumps(data)


@dataclass
class LSPResponse:
    """LSP 响应"""
    id: int
    result: Optional[Any] = None
    error: Optional[dict] = None
    jsonrpc: str = "2.0"

    @classmethod
    def from_json(cls, data: dict) -> "LSPResponse":
        return cls(
            id=data.get("id", 0),
            result=data.get("result"),
            error=data.get("error"),
        )


@dataclass
class Diagnostic:
    """LSP 诊断信息"""
    range_start_line: int
    range_start_char: int
    range_end_line: int
    range_end_char: int
    severity: int  # 1=Error, 2=Warning, 3=Info, 4=Hint
    message: str
    source: str = "lean4"

    @classmethod
    def from_dict(cls, data: dict) -> "Diagnostic":
        range_data = data.get("range", {})
        start = range_data.get("start", {})
        end = range_data.get("end", {})
        return cls(
            range_start_line=start.get("line", 0),
            range_start_char=start.get("character", 0),
            range_end_line=end.get("line", 0),
            range_end_char=end.get("character", 0),
            severity=data.get("severity", 1),
            message=data.get("message", ""),
            source=data.get("source", "lean4"),
        )


def encode_message(content: str) -> bytes:
    """
    编码 LSP 消息（添加 Content-Length 头）

    Args:
        content: JSON 字符串

    Returns:
        完整的 LSP 消息（bytes）
    """
    content_bytes = content.encode("utf-8")
    header = f"Content-Length: {len(content_bytes)}\r\n\r\n"
    return header.encode("ascii") + content_bytes


def decode_message(data: bytes) -> tuple[Optional[dict], bytes]:
    """
    解码 LSP 消息

    Args:
        data: 接收到的原始数据

    Returns:
        (解析的消息, 剩余数据)
    """
    # 查找 header 结束
    header_end = data.find(b"\r\n\r\n")
    if header_end == -1:
        return None, data

    # 解析 header
    header = data[:header_end].decode("ascii")
    content_length = 0
    for line in header.split("\r\n"):
        if line.lower().startswith("content-length:"):
            content_length = int(line.split(":")[1].strip())
            break

    if content_length == 0:
        return None, data

    # 检查内容是否完整
    content_start = header_end + 4
    if len(data) < content_start + content_length:
        return None, data

    # 解析 JSON
    content = data[content_start:content_start + content_length]
    remaining = data[content_start + content_length:]

    try:
        message = json.loads(content.decode("utf-8"))
        return message, remaining
    except json.JSONDecodeError:
        return None, remaining
