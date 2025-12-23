"""
File Watcher

监听 .ilean 文件变化（Lean 编译产物）
用户修改 .lean 后，Lean LSP 自动编译，.ilean 几乎实时更新
"""

from pathlib import Path
from typing import Callable, Awaitable
import asyncio


class FileWatcher:
    """监听 .ilean 文件变化"""

    def __init__(self, project_path: str):
        self.project_path = Path(project_path)
        self._running = False
        self._task: asyncio.Task | None = None

    @property
    def ilean_dir(self) -> Path:
        """返回 .ilean 文件所在目录"""
        return self.project_path / ".lake" / "build" / "lib"

    async def start(self, callback: Callable[[str], Awaitable[None]]):
        """
        开始监听 .ilean 文件变化
        当文件被修改时，调用 callback(file_path)
        """
        from watchfiles import awatch

        self._running = True

        # 监听 .lake/build/lib 目录下的 .ilean 文件
        watch_path = self.ilean_dir
        if not watch_path.exists():
            print(f"[FileWatcher] Warning: {watch_path} does not exist, waiting for lake build...")

        async for changes in awatch(self.project_path):
            if not self._running:
                break
            for change_type, path in changes:
                if path.endswith(".ilean"):
                    await callback(path)

    async def stop(self):
        """停止监听"""
        self._running = False
        if self._task:
            self._task.cancel()
            self._task = None
