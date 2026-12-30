import asyncio
import time
from collections import Counter
from dataclasses import dataclass
from typing import Optional
import docker
from docker.errors import APIError, NotFound
import requests


@dataclass
class RunResult:
    task_id: str
    status: str
    exit_code: Optional[int]
    stdout: str
    stderr: str
    duration_ms: int


def run_in_sandbox_sync(task_id: str, code: str, timeout_sec: int = 2) -> RunResult:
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

        return RunResult(task_id, status, exit_code, stdout, stderr, duration_ms)

    finally:
        if container is not None:
            try:
                container.remove(force=True)
            except NotFound:
                pass
        client.close()


async def run_with_semaphore(sem: asyncio.Semaphore, task_id: str, code: str, timeout_sec: int = 2) -> RunResult:
    # TODO 1（你来亲手敲，共 2 行）：
    # 使用 async with sem 拿限流门票，并用 await asyncio.to_thread(...) 在后台线程里调用 run_in_sandbox_sync 并返回结果
    async with sem:
        return await asyncio.to_thread(run_in_sandbox_sync,task_id,code,timeout_sec)
        # return run_in_sandbox_sync(task_id, code, timeout_sec)
    


async def main() -> None:
    tasks = [
        ("T1_计算任务A", "import time; time.sleep(1); print('A done')"),
        ("T2_计算任务B", "import time; time.sleep(1); print('B done')"),
        ("T3_计算任务C", "import time; time.sleep(1); print('C done')"),
        ("T4_计算任务D", "import time; time.sleep(1); print('D done')"),
        ("T5_计算任务E", "import time; time.sleep(1); print('E done')"),
        ("T6_报错任务", "import time; time.sleep(0.5); x = 1 / 0"),
        ("T7_内存OOM", "print('吃内存...'); a = 'x' * (200 * 1024 * 1024)"),
        ("T8_死循环超时", "print('卡死中...');\nwhile True:\n    pass"),
    ]

    print("--- 1. 串行排队跑 8 个沙箱 ---")
    t0 = time.perf_counter()
    serial_results = [run_in_sandbox_sync(tid, code, timeout_sec=2) for tid, code in tasks]
    serial_sec = time.perf_counter() - t0
    print(f"串行总耗时: {serial_sec:.2f}s | 吞吐量: {len(tasks) / serial_sec:.2f} tasks/s")

    print("\n--- 2. 异步并发跑 8 个沙箱 (Semaphore 限流阀 = 4) ---")
    t1 = time.perf_counter()

    # TODO 2（你来亲手敲，约 3 行）：
    # (1) 创建一个并发上限为 4 的信号量 sem = ...
    # (2) 构造协程列表 coros（遍历 tasks 调用 run_with_semaphore）
    # (3) 用 await asyncio.gather(*coros) 并发执行并拿到结果列表 async_results
    sem = asyncio.Semaphore(4)
    coros = [run_with_semaphore(sem,tid,code,timeout_sec=2) for tid,code in tasks]
    async_results = await asyncio.gather(*coros)

    async_sec = time.perf_counter() - t1

    for r in async_results:
        print(f"  [{r.task_id}] {r.status:13s} | code={str(r.exit_code):4s} | {r.duration_ms:4d}ms | out={r.stdout[:25]}")

    # TODO 3（你来亲手敲，约 2 行）：
    # 用上面已导入的 Counter 统计 async_results 中每种 r.status 分别出现了几次并打印出来
    # 再打印出 异步并发总耗时、吞吐量(tasks/s) 和 加速比(serial_sec / async_sec)
    stats = Counter(r.status for r in async_results)
    print(f"\n状态统计：{dict(stats)}")
    print(f"异步并发总耗时：{async_sec:.2f}s | 吞吐量：{len(tasks) / async_sec:.2f} tasks/s")
    print(f"加速比：{serial_sec / async_sec:.2f}x !")


if __name__ == "__main__":
    asyncio.run(main())
