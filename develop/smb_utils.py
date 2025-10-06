# smb_utils.py
import os
from smb_client import SMBClient
from typing import Generator, Tuple, List
from modules.config import SMB_MAX_WORKERS

def smb_walk_compatible(smb_client: SMBClient, top: str, followlinks: bool = False) -> Generator[Tuple[str, List[str], List[str]], None, None]:
    """
    与 os.walk 兼容的 SMB 遍历函数
    
    Args:
        smb_client: SMB 客户端实例
        top: SMB 路径
        followlinks: 是否跟随符号链接
    
    Yields:
        (dirpath, dirnames, filenames) - 与 os.walk 相同的格式
    """
    yield from smb_client.smb_walk(top, followlinks)

def smb_walk_parallel_compatible(smb_client: SMBClient, top: str, max_workers: int = None) -> Generator[Tuple[str, List[str], List[str]], None, None]:
    """
    并行版本的兼容 SMB 遍历函数
    
    Args:
        smb_client: SMB 客户端实例
        top: SMB 路径
        max_workers: 最大工作线程数
    
    Yields:
        (dirpath, dirnames, filenames) - 与 os.walk 相同的格式
    """
    max_workers = max_workers or SMB_MAX_WORKERS
    yield from smb_client.smb_walk_parallel(top, max_workers)

def compare_walk_functions():
    """比较不同遍历函数的性能"""
    import time
    
    smb_client = SMBClient()
    root_path = smb_client.get_root_path()
    
    print("=== SMB Walk Performance Comparison ===")
    
    # 测试普通遍历
    start_time = time.time()
    normal_count = 0
    for dirpath, dirnames, filenames in smb_walk_compatible(smb_client, root_path):
        normal_count += len(filenames) + len(dirnames)
        if normal_count > 1000:  # 限制测试数量
            break
    normal_time = time.time() - start_time
    print(f"Normal walk: {normal_count} items in {normal_time:.2f}s")
    
    # 测试并行遍历
    start_time = time.time()
    parallel_count = 0
    for dirpath, dirnames, filenames in smb_walk_parallel_compatible(smb_client, root_path):
        parallel_count += len(filenames) + len(dirnames)
        if parallel_count > 1000:  # 限制测试数量
            break
    parallel_time = time.time() - start_time
    print(f"Parallel walk: {parallel_count} items in {parallel_time:.2f}s")
    
    if normal_time > 0:
        speedup = normal_time / parallel_time if parallel_time > 0 else float('inf')
        print(f"Speedup: {speedup:.2f}x")