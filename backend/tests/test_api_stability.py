"""
API 稳定性测试

测试后端 API 在各种负载和并发条件下的稳定性：
1. 并发请求处理
2. WebSocket 连接稳定性
3. 长时间运行稳定性
4. 错误恢复能力
"""
import pytest
import asyncio
import time
import httpx
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from unittest.mock import patch, MagicMock


# ============================================
# 并发请求测试
# ============================================

class TestConcurrentRequests:
    """测试 API 在并发请求下的稳定性"""

    def test_concurrent_health_checks(self):
        """并发 health check 请求"""
        from astrolabe.server import app
        from fastapi.testclient import TestClient

        client = TestClient(app)
        num_requests = 50
        results = []

        def make_request():
            try:
                response = client.get("/api/health")
                return response.status_code == 200
            except Exception as e:
                return False

        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(make_request) for _ in range(num_requests)]
            for future in as_completed(futures):
                results.append(future.result())

        success_rate = sum(results) / len(results)
        assert success_rate >= 0.95, f"Success rate too low: {success_rate:.2%}"

    def test_concurrent_file_reads(self, tmp_path):
        """并发文件读取请求"""
        from astrolabe.server import app
        from fastapi.testclient import TestClient

        # 创建测试文件
        test_file = tmp_path / "test.lean"
        test_file.write_text("\n".join([f"line {i}" for i in range(1, 101)]))

        client = TestClient(app)
        num_requests = 30
        results = []

        def make_request():
            try:
                response = client.get(
                    "/api/file",
                    params={"path": str(test_file), "line": 50, "context": 10}
                )
                return response.status_code == 200
            except Exception as e:
                return False

        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(make_request) for _ in range(num_requests)]
            for future in as_completed(futures):
                results.append(future.result())

        success_rate = sum(results) / len(results)
        assert success_rate >= 0.95, f"Success rate too low: {success_rate:.2%}"

    def test_mixed_concurrent_operations(self, tmp_path):
        """混合并发操作（读文件、health check、project status）"""
        from astrolabe.server import app
        from fastapi.testclient import TestClient

        # 创建测试项目结构
        project_path = tmp_path / "test_project"
        project_path.mkdir()
        (project_path / "lakefile.lean").write_text("-- lakefile")
        (project_path / "Test.lean").write_text("theorem test : True := trivial")

        client = TestClient(app)
        num_requests = 60
        results = []

        def make_health_request():
            try:
                response = client.get("/api/health")
                return ("health", response.status_code == 200)
            except Exception:
                return ("health", False)

        def make_file_request():
            try:
                response = client.get(
                    "/api/file",
                    params={"path": str(project_path / "Test.lean"), "line": 1, "context": 5}
                )
                return ("file", response.status_code == 200)
            except Exception:
                return ("file", False)

        def make_status_request():
            try:
                response = client.get(
                    "/api/project/status",
                    params={"path": str(project_path)}
                )
                return ("status", response.status_code == 200)
            except Exception:
                return ("status", False)

        operations = [make_health_request, make_file_request, make_status_request]

        with ThreadPoolExecutor(max_workers=15) as executor:
            futures = []
            for i in range(num_requests):
                op = operations[i % len(operations)]
                futures.append(executor.submit(op))

            for future in as_completed(futures):
                results.append(future.result())

        # 按类型统计成功率
        by_type = {}
        for op_type, success in results:
            if op_type not in by_type:
                by_type[op_type] = {"success": 0, "total": 0}
            by_type[op_type]["total"] += 1
            if success:
                by_type[op_type]["success"] += 1

        for op_type, stats in by_type.items():
            rate = stats["success"] / stats["total"]
            assert rate >= 0.90, f"{op_type} success rate too low: {rate:.2%}"


# ============================================
# WebSocket 稳定性测试
# ============================================

class TestWebSocketStability:
    """测试 WebSocket 连接的稳定性"""

    def test_websocket_connect_disconnect_cycle(self, tmp_path):
        """WebSocket 连接断开循环测试"""
        from astrolabe.server import app
        from fastapi.testclient import TestClient

        # 创建测试项目
        project_path = tmp_path / "test_project"
        project_path.mkdir()

        client = TestClient(app)
        cycles = 10
        successful_cycles = 0

        for i in range(cycles):
            try:
                with client.websocket_connect(
                    f"/ws/watch?path={project_path}"
                ) as websocket:
                    # 接收连接确认
                    data = websocket.receive_json()
                    if data.get("type") == "connected":
                        successful_cycles += 1
            except Exception as e:
                print(f"Cycle {i} failed: {e}")

        success_rate = successful_cycles / cycles
        assert success_rate >= 0.90, f"WebSocket cycle success rate too low: {success_rate:.2%}"

    def test_websocket_multiple_clients(self, tmp_path):
        """多客户端同时连接 WebSocket"""
        from astrolabe.server import app
        from fastapi.testclient import TestClient

        project_path = tmp_path / "test_project"
        project_path.mkdir()

        num_clients = 5
        results = []

        def connect_client(client_id):
            try:
                client = TestClient(app)
                with client.websocket_connect(
                    f"/ws/watch?path={project_path}"
                ) as websocket:
                    data = websocket.receive_json()
                    return data.get("type") == "connected"
            except Exception as e:
                print(f"Client {client_id} failed: {e}")
                return False

        with ThreadPoolExecutor(max_workers=num_clients) as executor:
            futures = [executor.submit(connect_client, i) for i in range(num_clients)]
            for future in as_completed(futures):
                results.append(future.result())

        success_rate = sum(results) / len(results)
        assert success_rate >= 0.80, f"Multi-client success rate too low: {success_rate:.2%}"

    def test_status_websocket_stability(self, tmp_path):
        """Status WebSocket 连接稳定性"""
        from astrolabe.server import app
        from fastapi.testclient import TestClient

        project_path = tmp_path / "test_project"
        project_path.mkdir()

        client = TestClient(app)
        cycles = 5
        successful_cycles = 0

        for i in range(cycles):
            try:
                with client.websocket_connect(
                    f"/ws/status?path={project_path}"
                ) as websocket:
                    data = websocket.receive_json()
                    if data.get("type") == "connected":
                        successful_cycles += 1
            except Exception as e:
                print(f"Status WS cycle {i} failed: {e}")

        success_rate = successful_cycles / cycles
        assert success_rate >= 0.80, f"Status WebSocket success rate too low: {success_rate:.2%}"


# ============================================
# 响应时间测试
# ============================================

class TestResponseTimes:
    """测试 API 响应时间"""

    def test_health_check_response_time(self):
        """Health check 应该在 100ms 内响应"""
        from astrolabe.server import app
        from fastapi.testclient import TestClient

        client = TestClient(app)
        times = []

        for _ in range(20):
            start = time.time()
            response = client.get("/api/health")
            elapsed = time.time() - start
            times.append(elapsed)
            assert response.status_code == 200

        avg_time = sum(times) / len(times)
        max_time = max(times)

        assert avg_time < 0.1, f"Average response time too slow: {avg_time:.3f}s"
        assert max_time < 0.5, f"Max response time too slow: {max_time:.3f}s"

    def test_file_read_response_time(self, tmp_path):
        """文件读取应该在 200ms 内响应"""
        from astrolabe.server import app
        from fastapi.testclient import TestClient

        # 创建一个较大的测试文件
        test_file = tmp_path / "large.lean"
        test_file.write_text("\n".join([f"-- line {i}" for i in range(1, 10001)]))

        client = TestClient(app)
        times = []

        for _ in range(10):
            start = time.time()
            response = client.get(
                "/api/file",
                params={"path": str(test_file), "line": 5000, "context": 100}
            )
            elapsed = time.time() - start
            times.append(elapsed)
            assert response.status_code == 200

        avg_time = sum(times) / len(times)
        max_time = max(times)

        assert avg_time < 0.2, f"Average file read time too slow: {avg_time:.3f}s"
        assert max_time < 1.0, f"Max file read time too slow: {max_time:.3f}s"


# ============================================
# 错误恢复测试
# ============================================

class TestErrorRecovery:
    """测试 API 的错误恢复能力"""

    def test_invalid_path_handling(self):
        """处理无效路径时不应崩溃"""
        from astrolabe.server import app
        from fastapi.testclient import TestClient

        client = TestClient(app)

        # 测试各种无效路径
        invalid_paths = [
            "/nonexistent/file.lean",
            "",
            "../../../etc/passwd",
            "file://test.lean",
            "\x00null\x00",
        ]

        for path in invalid_paths:
            try:
                response = client.get("/api/file", params={"path": path, "line": 1, "context": 5})
                # 应该返回错误状态码，而不是崩溃
                assert response.status_code in [400, 404, 422, 500]
            except Exception as e:
                pytest.fail(f"Server crashed on invalid path '{path}': {e}")

        # 确认服务仍然正常工作
        response = client.get("/api/health")
        assert response.status_code == 200

    def test_malformed_json_handling(self):
        """处理畸形 JSON 时不应崩溃"""
        from astrolabe.server import app
        from fastapi.testclient import TestClient

        client = TestClient(app)

        # 发送畸形 JSON
        malformed_jsons = [
            "{invalid}",
            '{"path": }',
            "",
            "null",
            '{"path": "\x00"}',
        ]

        for json_str in malformed_jsons:
            try:
                response = client.post(
                    "/api/project/load",
                    content=json_str,
                    headers={"Content-Type": "application/json"}
                )
                assert response.status_code in [400, 422, 500]
            except Exception as e:
                pytest.fail(f"Server crashed on malformed JSON: {e}")

        # 确认服务仍然正常工作
        response = client.get("/api/health")
        assert response.status_code == 200

    def test_service_recovery_after_errors(self, tmp_path):
        """错误后服务应能正常恢复"""
        from astrolabe.server import app
        from fastapi.testclient import TestClient

        client = TestClient(app)

        # 1. 正常请求
        response = client.get("/api/health")
        assert response.status_code == 200

        # 2. 触发错误
        response = client.get("/api/file", params={"path": "/nonexistent", "line": 1})
        assert response.status_code in [404, 500]

        # 3. 再次正常请求
        response = client.get("/api/health")
        assert response.status_code == 200

        # 4. 创建有效文件并读取
        test_file = tmp_path / "test.lean"
        test_file.write_text("theorem test : True := trivial")

        response = client.get("/api/file", params={"path": str(test_file), "line": 1})
        assert response.status_code == 200


# ============================================
# 内存泄漏检测
# ============================================

class TestMemoryStability:
    """测试内存使用稳定性"""

    def test_repeated_project_loads_no_memory_leak(self, tmp_path):
        """重复加载项目不应导致内存泄漏"""
        from astrolabe.server import app, _projects
        from fastapi.testclient import TestClient

        # 创建测试项目
        project_path = tmp_path / "test_project"
        project_path.mkdir()
        (project_path / "lakefile.lean").write_text("-- lakefile")
        lean_file = project_path / "Test.lean"
        lean_file.write_text("theorem test : True := trivial")

        client = TestClient(app)

        # 记录初始项目数
        initial_count = len(_projects)

        # 多次加载同一项目
        for i in range(10):
            response = client.post(
                "/api/project/load",
                json={"path": str(project_path)}
            )
            # 可能成功或失败（取决于项目是否有效），但不应崩溃

        # 项目数不应无限增长（同一项目应该被复用或替换）
        final_count = len(_projects)
        assert final_count <= initial_count + 1, \
            f"Project count grew unexpectedly: {initial_count} -> {final_count}"


# ============================================
# 超时测试
# ============================================

class TestTimeouts:
    """测试请求超时处理"""

    def test_large_file_read_timeout(self, tmp_path):
        """大文件读取应该有合理的超时"""
        from astrolabe.server import app
        from fastapi.testclient import TestClient

        # 创建一个非常大的文件
        large_file = tmp_path / "huge.lean"
        # 100,000 行，每行约 50 字符
        large_file.write_text("\n".join([f"-- This is line number {i:06d}" for i in range(100000)]))

        client = TestClient(app)

        start = time.time()
        response = client.get(
            "/api/file",
            params={"path": str(large_file), "line": 50000, "context": 100000}
        )
        elapsed = time.time() - start

        # 即使读取全部内容，也应该在合理时间内完成
        assert elapsed < 10.0, f"Large file read took too long: {elapsed:.2f}s"
        assert response.status_code == 200


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
