import time
from dataclasses import dataclass
from typing import Optional
import docker
from docker.errors import APIError, NotFound
import requests


@dataclass
class RunResult:
    status: str
    exit_code: Optional[int]
    stdout: str
    stderr: str
    duration_ms: int


def run_in_sandbox(code: str, timeout_sec: int = 3) -> RunResult:
    client = docker.from_env()
    container = None
    start = time.perf_counter()

    try:
        container = client.containers.run(
            image="python:3.11-slim",
            command=["python", "-B", "-u", "-c", code],
            detach=True,
            network_mode="none",
            read_only=True,
            tmpfs={"/tmp": "rw,noexec,nosuid,size=32m"},
            mem_limit="128m",
            memswap_limit="128m",
            nano_cpus=500_000_000,
            pids_limit=64,
            user="65534:65534",
        )

        try:
            wait_res = container.wait(timeout=timeout_sec)
            exit_code = wait_res.get("StatusCode", -1)
            timed_out = False
        except (requests.exceptions.ReadTimeout, requests.exceptions.ConnectionError):
            timed_out = True
            exit_code = None
            try:
                container.kill()
            except APIError:
                pass

        stdout = container.logs(stdout=True, stderr=False).decode("utf-8", errors="replace").strip()
        stderr = container.logs(stdout=False, stderr=True).decode("utf-8", errors="replace").strip()
        duration_ms = int((time.perf_counter() - start) * 1000)

        if timed_out:
            status = "TIMEOUT"
        elif exit_code == 137:
            status = "OOM_KILLED"
        elif exit_code == 0:
            status = "SUCCESS"
        else:
            status = "RUNTIME_ERROR"

        return RunResult(status, exit_code, stdout, stderr, duration_ms)

    finally:
        if container is not None:
            try:
                container.remove(force=True)
            except NotFound:
                pass


if __name__ == "__main__":
    test_cases = {
        "1_正常代码": "print('2 + 3 =', 2 + 3)",
        "2_报错代码": "print('准备除零...'); x = 1 / 0",
        "3_吃内存OOM": "print('开始吃内存...'); a = 'x' * (200 * 1024 * 1024)",
        "4_死循环超时": "print('进入死循环...', flush=True)\nwhile True:\n    pass",
    }

    for name, code in test_cases.items():
        res = run_in_sandbox(code, timeout_sec=3)
        print(f"\n=== {name} ===")
        print(f"状态: {res.status} | 退出码: {res.exit_code} | 耗时: {res.duration_ms}ms")
        if res.stdout:
            print(f"[stdout] {res.stdout}")
        if res.stderr:
            print(f"[stderr] {res.stderr}")
