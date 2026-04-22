"""
进程清理机制：
- 每5分钟扫描一次，清理疑似遗留的 node/chrome/headless/msedge 等进程。
- 通过在上下文登记活跃 PID 及其祖先链，避免误杀仍在执行的 lighthouse/无头浏览器/Playwright 等进程。

判定规则（尽量保守，避免误杀）：
- 若进程 PID 或其任一祖先 PID 在活跃集合中，则跳过。
- 仅处理候选家族：node、chrome、chromium、google-chrome、headless_shell、msedge、playwright、ms-playwright。
- 满足以下任一条件将尝试清理：
  1) 孤儿进程（无父进程或父进程不存在）且创建时间超过 STALE_TTL。
  2) 进程空闲（CPU 使用率接近 0）且创建时间超过 STALE_TTL。

核心修复：
- 僵尸进程（zombie）本身不可被 kill。
- 如果僵尸进程的父进程是应用主进程，发送 SIGCHLD 信号触发主进程回收，而不是终止主进程。
- 如果僵尸进程的父进程是其他进程且不在保护列表中，才尝试终止父进程树。
"""

import asyncio
import os
import signal
import time
from typing import Dict, Optional, Set, Iterable, DefaultDict

import psutil

from logging_config import LoggerFactory
from src.fastapi_context import fastapi_context


logger = LoggerFactory.get_logger(__name__)


CONTEXT_KEY = "process_manager"

# 默认判定为"陈旧"的阈值（秒）——尽量保守
DEFAULT_STALE_TTL_SECONDS = int(os.getenv("PROCESS_CLEAN_STALE_TTL", "1800"))  # 30 分钟
# 更短的孤儿进程 TTL（更激进）
DEFAULT_ORPHAN_TTL_SECONDS = int(os.getenv("PROCESS_CLEAN_ORPHAN_TTL", "300"))   # 5 分钟
# 僵尸进程父进程清理阈值（设为1表示只要有僵尸就清理父进程）
ZOMBIE_PARENT_THRESHOLD = int(os.getenv("PROCESS_CLEAN_ZOMBIE_PARENT_THRESHOLD", "1"))
FORCE_KILL_ORPHAN_CHROME = os.getenv("PROCESS_CLEAN_FORCE_KILL_ORPHAN_CHROME", "true").lower() in {"1","true","yes","on"}
# 是否激进清理僵尸（直接清理所有候选家族僵尸的父进程，无需等待阈值）
AGGRESSIVE_ZOMBIE_CLEANUP = os.getenv("PROCESS_CLEAN_AGGRESSIVE_ZOMBIE", "true").lower() in {"1","true","yes","on"}

# 定义候选进程家族（小写匹配）
PROCESS_FAMILIES = {
    "node", "node.exe",
    "chrome", "chrome.exe", "chromium", "chromium-browser", "google-chrome", "google-chrome-stable",
    "headless_shell",
    "msedge", "msedge.exe",
    "playwright", "ms-playwright"
}

CHROME_FAMILIES = {
    "chrome", "chrome.exe", "chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "headless_shell", "msedge", "msedge.exe"
}


def _get_context() -> Dict:
    ctx = fastapi_context.get_context(CONTEXT_KEY)
    if ctx is None:
        fastapi_context.add_context(CONTEXT_KEY, active_pids={}, updated_at=time.time())
        ctx = fastapi_context.get_context(CONTEXT_KEY)
    return ctx


def register_active_pid(pid: int, kind: str, ttl_seconds: Optional[int] = None) -> None:
    """登记活跃 PID（例如正在运行的 lighthouse node 进程）。"""
    if pid <= 0:
        return
    ctx = _get_context()
    active: Dict[int, Dict] = ctx.get("active_pids", {})
    expire_at = time.time() + (ttl_seconds if ttl_seconds is not None else DEFAULT_STALE_TTL_SECONDS)
    active[pid] = {"kind": kind, "expire_at": expire_at}
    ctx["active_pids"] = active
    ctx["updated_at"] = time.time()


def unregister_active_pid(pid: int) -> None:
    ctx = _get_context()
    active: Dict[int, Dict] = ctx.get("active_pids", {})
    if pid in active:
        active.pop(pid, None)
        ctx["active_pids"] = active
        ctx["updated_at"] = time.time()


def _send_sigchld_to_pid(pid: int) -> bool:
    """
    向指定进程发送 SIGCHLD 信号，触发其回收僵尸进程
    
    Args:
        pid: 目标进程的PID
        
    Returns:
        bool: 是否成功发送信号
    """
    try:
        os.kill(pid, signal.SIGCHLD)
        return True
    except (ProcessLookupError, PermissionError, OSError) as e:
        logger.warning(f"无法向进程 {pid} 发送 SIGCHLD 信号: {e}")
        return False


def _reap_zombies_nonblocking() -> int:
    """
    非阻塞地回收所有僵尸进程（使用 waitpid 的 WNOHANG 选项）
    
    Returns:
        int: 回收的僵尸进程数量
    """
    reaped_count = 0
    try:
        while True:
            # WNOHANG 表示非阻塞模式，如果没有任何子进程退出，立即返回
            # 注意：在 Unix 系统上，waitpid(-1, ...) 会等待任何子进程
            # 但我们只需要检查当前进程的直接子进程，所以使用 os.getpid()
            try:
                # 使用 waitpid(-1, os.WNOHANG) 等待任何子进程，非阻塞模式
                pid, status = os.waitpid(-1, os.WNOHANG)
                if pid == 0:
                    # 没有更多可回收的进程
                    break
                reaped_count += 1
                logger.debug(f"回收了僵尸进程 pid={pid} status={status}")
            except ChildProcessError:
                # 没有子进程了
                break
            except OSError as e:
                # 其他错误（如权限问题）
                logger.debug(f"waitpid 遇到错误: {e}")
                break
    except Exception as e:
        logger.error(f"回收僵尸进程时出错: {e}")
    
    return reaped_count


def setup_sigchld_handler():
    """
    设置 SIGCHLD 信号处理器，用于自动回收僵尸进程
    注意：这个函数应该在应用启动时调用一次
    """
    def sigchld_handler(signum, frame):
        """SIGCHLD 信号处理器：当子进程终止时触发"""
        try:
            reaped = _reap_zombies_nonblocking()
            if reaped > 0:
                logger.debug(f"SIGCHLD 信号处理器回收了 {reaped} 个僵尸进程")
        except Exception as e:
            logger.error(f"SIGCHLD 信号处理器出错: {e}")
    
    try:
        # 注册 SIGCHLD 信号处理器
        # 注意：在某些系统上，可能需要使用 signal.SIG_DFL 或自定义处理
        if hasattr(signal, 'SIGCHLD'):
            signal.signal(signal.SIGCHLD, sigchld_handler)
            logger.info("SIGCHLD 信号处理器已注册，将自动回收僵尸进程")
        else:
            # Windows 系统不支持 SIGCHLD
            logger.warning("当前系统不支持 SIGCHLD 信号（可能是 Windows）")
    except (ValueError, OSError) as e:
        logger.warning(f"注册 SIGCHLD 信号处理器失败: {e}，将使用定期清理机制")


def _prune_expired_active() -> Set[int]:
    ctx = _get_context()
    active: Dict[int, Dict] = ctx.get("active_pids", {})
    now = time.time()
    expired = [pid for pid, meta in active.items() if meta.get("expire_at", 0) < now]
    for pid in expired:
        active.pop(pid, None)
    ctx["active_pids"] = active
    ctx["updated_at"] = now
    return set(active.keys())


def _collect_ancestors(pid: int, limit: int = 25) -> Set[int]:
    ancestors: Set[int] = set()
    try:
        p = psutil.Process(pid)
        for _ in range(limit):
            try:
                parent = p.parent()
            except Exception:
                break
            if not parent:
                break
            ancestors.add(parent.pid)
            p = parent
    except Exception:
        pass
    return ancestors


def _is_candidate_process(p: psutil.Process) -> bool:
    try:
        name = (p.name() or "").lower()
        if name in PROCESS_FAMILIES:
            return True
        # 额外从命令行判断
        cmd = " ".join(p.cmdline()).lower()
        for key in PROCESS_FAMILIES:
            if key in cmd:
                return True
    except Exception:
        return False
    return False


def _collect_descendants(pid: int) -> Set[int]:
    descendants: Set[int] = set()
    try:
        p = psutil.Process(pid)
        for child in p.children(recursive=True):
            descendants.add(child.pid)
    except Exception:
        pass
    return descendants


def _is_orphan(p: psutil.Process) -> bool:
    try:
        parent = p.parent()
        return parent is None or (parent and not parent.is_running())
    except Exception:
        return False


async def _terminate_process_tree(p: psutil.Process, graceful_timeout: float = 5.0) -> None:
    try:
        children = p.children(recursive=True)
        for c in children:
            try:
                c.terminate()
            except Exception:
                pass
        try:
            p.terminate()
        except Exception:
            pass

        try:
            gone, alive = psutil.wait_procs(children + [p], timeout=graceful_timeout)
            for a in alive:
                try:
                    a.kill()
                except Exception:
                    pass
        except Exception:
            # 最后兜底再尝试强杀主进程
            try:
                p.kill()
            except Exception:
                pass
    except Exception as e:
        logger.error(f"终止进程树失败 pid={p.pid}: {e}")


async def scan_and_cleanup(stale_ttl_seconds: int = DEFAULT_STALE_TTL_SECONDS) -> None:
    """扫描并清理疑似遗留进程。"""
    try:
        # 统计信息
        stats = {
            "protected_count": 0,
            "scanned": 0,
            "zombie_parent_total": 0,
            "zombie_parents_over_threshold": 0,
            "zombies_reaped_by_sigchld": 0,  # 通过 SIGCHLD 回收的僵尸进程数
            "orphan_chrome_killed": 0,
            "orphan_killed": 0,
            "aged_killed": 0,
            "total_killed": 0,
        }

        now = time.time()
        
        # 关键修复：首先将应用主进程及其整个进程树（祖先和后代）添加到保护集合
        # 这是最重要的保护，防止误杀应用本身
        current_pid = os.getpid()
        app_ancestors = _collect_ancestors(current_pid)
        app_descendants = _collect_descendants(current_pid)
        app_protected: Set[int] = {current_pid} | app_ancestors | app_descendants
        
        active_pids = _prune_expired_active()
        active_ancestors: Set[int] = set()
        active_descendants: Set[int] = set()
        for pid in list(active_pids):
            active_ancestors |= _collect_ancestors(pid)
            active_descendants |= _collect_descendants(pid)
        # 合并应用进程树保护和注册的活跃进程保护
        protected: Set[int] = app_protected | active_pids | active_ancestors | active_descendants
        stats["protected_count"] = len(protected)
        
        # 记录应用进程保护信息（用于调试）
        logger.debug(
            f"进程保护集合: 应用主进程={current_pid} 祖先数={len(app_ancestors)} 后代数={len(app_descendants)} "
            f"注册活跃PID数={len(active_pids)} 总保护数={len(protected)}"
        )

        candidates: Iterable[psutil.Process] = psutil.process_iter([
            "pid", "ppid", "name", "cmdline", "create_time", "status"
        ])

        # 第一轮：统计僵尸进程按父进程聚合，直接清理父进程树（若不受保护）
        # 僵尸进程本身不可能是活跃的lighthouse任务（lighthouse是活跃运行进程）
        zombie_parent_count: Dict[int, int] = {}
        zombie_parents: Dict[int, psutil.Process] = {}
        zombie_details: Dict[int, list] = {}  # 记录每个父进程的僵尸子进程详情
        proc_cache: Dict[int, psutil.Process] = {}
        for p in candidates:
            try:
                proc_cache[p.pid] = p
            except Exception:
                pass

        for p in list(proc_cache.values()):
            try:
                if p.pid == current_pid:
                    continue
                if not _is_candidate_process(p):
                    continue
                if p.status() == psutil.STATUS_ZOMBIE:
                    parent = p.parent()
                    if parent and parent.is_running():
                        if parent.pid not in zombie_parent_count:
                            zombie_parent_count[parent.pid] = 0
                            zombie_parents[parent.pid] = parent
                            zombie_details[parent.pid] = []
                        zombie_parent_count[parent.pid] += 1
                        zombie_details[parent.pid].append({
                            "pid": p.pid,
                            "name": p.name(),
                            "ppid": parent.pid
                        })
            except Exception:
                continue

        stats["zombie_parent_total"] = len(zombie_parent_count)
        stats["zombies_reaped_by_sigchld"] = 0  # 通过 SIGCHLD 回收的僵尸进程数
        
        for parent_pid, count in list(zombie_parent_count.items()):
            try:
                parent = zombie_parents.get(parent_pid)
                if not parent or not parent.is_running():
                    continue
                
                # 核心修复：如果僵尸进程的父进程是应用主进程，发送 SIGCHLD 信号并手动回收
                # 而不是终止主进程（这会导致应用被关闭）
                # 双重保险：先发送信号触发信号处理器，再手动回收确保全部清理
                if parent_pid == current_pid:
                    zombie_sample = zombie_details[parent_pid][:3]  # 取前3个样本
                    logger.info(
                        f"检测到主进程的僵尸子进程（数量={count}），发送 SIGCHLD 信号并回收 "
                        f"样本={zombie_sample}"
                    )
                    # 先发送 SIGCHLD 信号触发已注册的信号处理器
                    _send_sigchld_to_pid(parent_pid)
                    # 等待一小段时间让信号处理器执行
                    await asyncio.sleep(0.1)
                    # 再手动非阻塞回收僵尸进程（双重保险）
                    reaped = _reap_zombies_nonblocking()
                    stats["zombies_reaped_by_sigchld"] += reaped
                    if reaped > 0:
                        logger.info(f"成功在主进程中回收了 {reaped} 个僵尸进程（信号处理器可能已回收部分）")
                    elif count > 0:
                        # 如果检测到僵尸但回收失败，可能是权限问题或进程已被回收
                        logger.warning(
                            f"检测到 {count} 个僵尸进程但回收失败，可能已被信号处理器回收或权限不足"
                        )
                    continue
                
                # 如果是受保护的进程（但不是主进程），跳过清理
                if parent_pid in protected:
                    logger.debug(f"跳过受保护的僵尸父进程 pid={parent_pid} 僵尸数={count}")
                    continue
                
                # 激进模式：直接清理所有产生候选家族僵尸的父进程
                # 保守模式：需要达到阈值才清理
                should_kill = AGGRESSIVE_ZOMBIE_CLEANUP or (count >= ZOMBIE_PARENT_THRESHOLD)
                
                if should_kill:
                    try:
                        zombie_sample = zombie_details[parent_pid][:3]  # 取前3个样本
                        logger.warning(
                            f"清理僵尸父进程树 pid={parent_pid} name={parent.name()} "
                            f"僵尸数={count} 样本={zombie_sample}"
                        )
                        await _terminate_process_tree(parent)
                        stats["zombie_parents_over_threshold"] += 1
                    except Exception as e:
                        logger.error(f"清理僵尸父进程失败 pid={parent_pid}: {e}")
            except Exception:
                continue
        
        # 在扫描结束后，再次尝试回收主进程的僵尸子进程（以防遗漏）
        try:
            final_reaped = _reap_zombies_nonblocking()
            if final_reaped > 0:
                stats["zombies_reaped_by_sigchld"] += final_reaped
                logger.info(f"扫描结束后额外回收了 {final_reaped} 个僵尸进程")
        except Exception as e:
            logger.debug(f"最终回收尝试失败: {e}")

        # 第二轮：逐个候选进程清理
        for p in list(proc_cache.values()):
            try:
                # 三重保护：1) 直接检查当前进程 2) 检查保护集合 3) 检查祖先链
                if p.pid == current_pid:
                    continue

                # 仅处理候选家族，尽量减少误杀面
                if not _is_candidate_process(p):
                    continue

                stats["scanned"] += 1

                # 检查是否在保护集合中
                if p.pid in protected:
                    continue

                # 检查是否为受保护进程的祖先或后代
                ancestors = _collect_ancestors(p.pid)
                descendants = _collect_descendants(p.pid)
                if ancestors & protected or descendants & protected:
                    logger.debug(f"跳过受保护进程的关联进程 pid={p.pid} name={p.name()}")
                    continue

                name = (p.name() or "").lower()
                status = p.status()
                create_time = getattr(p, "create_time", lambda: 0)() or 0
                age = now - create_time if create_time else 0

                is_zombie = (status == psutil.STATUS_ZOMBIE)
                is_orphan = _is_orphan(p)

                # 更激进策略：
                # - 僵尸：已在父进程阶段处理，这里跳过
                # - 孤儿：超过更短TTL直接清理
                # - 孤儿的Chrome家族：可配置为立即清理
                # - 普通候选：超过 stale_ttl_seconds 直接清理（不再依赖 CPU 条件）

                if is_zombie:
                    # 僵尸进程无法直接 kill，尝试保守性处置其父进程（若存在且也满足清理条件且不在保护集）
                    # 第一轮已聚合处理父进程，避免重复；这里直接跳过
                    continue

                if is_orphan:
                    if name in CHROME_FAMILIES and FORCE_KILL_ORPHAN_CHROME:
                        logger.warning(f"清理孤儿Chrome家族进程 pid={p.pid} name={name}（立即清理）")
                        await _terminate_process_tree(p)
                        stats["orphan_chrome_killed"] += 1
                        stats["total_killed"] += 1
                        continue
                    if age > DEFAULT_ORPHAN_TTL_SECONDS:
                        logger.warning(f"清理孤儿进程 pid={p.pid} name={name} age={int(age)}s 超过阈值 {DEFAULT_ORPHAN_TTL_SECONDS}s")
                        await _terminate_process_tree(p)
                        stats["orphan_killed"] += 1
                        stats["total_killed"] += 1
                        continue

                if age > stale_ttl_seconds:
                    logger.warning(f"清理老化进程 pid={p.pid} name={name} age={int(age)}s 超过阈值 {stale_ttl_seconds}s")
                    await _terminate_process_tree(p)
                    stats["aged_killed"] += 1
                    stats["total_killed"] += 1

            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
            except Exception as e:
                logger.error(f"扫描处理进程失败 pid={getattr(p, 'pid', '?')}: {e}")
        try:
            logger.info(
                "进程清理统计: protected=%s scanned=%s zombie_parents_over_threshold=%s/%s "
                "zombies_reaped_by_sigchld=%s orphan_chrome_killed=%s orphan_killed=%s aged_killed=%s total_killed=%s "
                "config(stale_ttl=%ss orphan_ttl=%ss kill_orphan_chrome=%s threshold=%s)",
                stats["protected_count"], stats["scanned"], stats["zombie_parents_over_threshold"], stats["zombie_parent_total"],
                stats["zombies_reaped_by_sigchld"], stats["orphan_chrome_killed"], stats["orphan_killed"], 
                stats["aged_killed"], stats["total_killed"],
                stale_ttl_seconds, DEFAULT_ORPHAN_TTL_SECONDS, FORCE_KILL_ORPHAN_CHROME, ZOMBIE_PARENT_THRESHOLD
            )
        except Exception:
            pass
    except Exception as e:
        logger.error(f"进程清理任务执行失败: {e}")


async def start_periodic_cleanup(interval_seconds: int = 300, initial_delay: int = 10) -> None:
    """以固定间隔执行清理任务。"""
    # 先等待一小段时间让应用完全启动，避免阻塞启动流程
    logger.info(f"进程清理任务已启动，将在 {initial_delay} 秒后执行首次清理")
    await asyncio.sleep(initial_delay)
    
    # 立即执行一次，以便在部署时即可清理遗留僵尸/孤儿
    try:
        logger.info("开始执行首次进程清理...")
        await scan_and_cleanup()
    except Exception as e:
        logger.error(f"首次进程清理失败: {e}")
    
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            await scan_and_cleanup()
        except Exception:
            pass


