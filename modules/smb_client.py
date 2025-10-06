# smb_client.py
from smbclient import scandir, stat, listdir
import os
import time
import logging
from .config import SMB_CONFIG, SMB_ROOT_PATH, SYSTEM_DIRS, SMB_MAX_WORKERS
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Generator, Tuple, List, Optional

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SMBClient:
    def __init__(self, server: str = None, share: str = None, username: str = None, 
                 password: str = None, port: int = None):
        """
        初始化 SMB 客户端
        
        Args:
            server: SMB 服务器地址
            share: 共享名称
            username: 用户名
            password: 密码
            port: SMB 端口
        """
        self.server = server or SMB_CONFIG['server']
        self.share = share or SMB_CONFIG['share']
        self.username = username or SMB_CONFIG['username']
        self.password = password or SMB_CONFIG['password']
        self.port = port or SMB_CONFIG['port']
        self.timeout = SMB_CONFIG.get('timeout', 30)
        self.max_retries = SMB_CONFIG.get('max_retries', 3)
        self.system_dirs = SYSTEM_DIRS
        
        # SMB 根路径
        self.root_path = SMB_ROOT_PATH
    def _normalize_path(self, path: str) -> str:
        """标准化 SMB 路径"""
        # 确保路径使用反斜杠
        normalized = path.replace('/', '\\')
        # 移除多余的反斜杠
        while '\\\\' in normalized:
            normalized = normalized.replace('\\\\', '\\')
        return normalized
    
    def _retry_operation(self, operation, *args, **kwargs):
        """重试操作"""
        last_exception = None
        
        for attempt in range(self.max_retries):
            try:
                return operation(*args, **kwargs)
            except Exception as e:
                last_exception = e
                logger.warning(f"操作失败 (尝试 {attempt + 1}/{self.max_retries}): {e}")
                if attempt < self.max_retries - 1:
                    time.sleep(2 ** attempt)  # 指数退避
        
        raise last_exception
    
    def smb_walk(self, top: str, followlinks: bool = False) -> Generator[Tuple[str, List[str], List[str]], None, None]:
        """
        模拟 os.walk，递归遍历 SMB 目录
        
        Args:
            top: SMB 路径，如 r"\\server\share\folder"
            followlinks: 是否跟随符号链接
        
        Yields:
            (dirpath, dirnames, filenames)
        """
        top = self._normalize_path(top)
        
        try:
            # 获取目录内容
            entries = self._retry_operation(
                scandir, 
                top, 
                username=self.username, 
                password=self.password, 
                port=self.port
            )
        except Exception as e:
            logger.error(f"无法访问 {top}: {e}")
            return

        dirs = []
        files = []

        # 分类目录和文件
        for entry in entries:
            try:
                # 跳过系统目录
                if entry.name in self.system_dirs:
                    continue
                
                if entry.is_dir(follow_symlinks=followlinks):
                    dirs.append(entry.name)
                else:
                    files.append(entry.name)
            except Exception as e:
                logger.warning(f"处理条目 {entry.name} 时出错: {e}")
                continue

        yield top, dirs, files

        # 递归遍历子目录
        for dirname in dirs:
            new_path = os.path.join(top, dirname).replace('/', '\\')
            try:
                yield from self.smb_walk(new_path, followlinks)
            except Exception as e:
                logger.error(f"递归遍历 {new_path} 时出错: {e}")
                continue

    def smb_walk_parallel(self, top: str, max_workers: int = None) -> Generator[Tuple[str, List[str], List[str]], None, None]:
        """
        并行遍历 SMB 目录（提高性能）
        
        Args:
            top: SMB 路径
            max_workers: 最大工作线程数
        
        Yields:
            (dirpath, dirnames, filenames)
        """
        max_workers = max_workers or SMB_MAX_WORKERS
        top = self._normalize_path(top)
        
        try:
            entries = self._retry_operation(
                scandir, 
                top, 
                username=self.username, 
                password=self.password, 
                port=self.port
            )
        except Exception as e:
            logger.error(f"无法访问 {top}: {e}")
            return

        dirs = []
        files = []

        # 分类目录和文件
        for entry in entries:
            try:
                if entry.name in self.system_dirs:
                    continue
                
                if entry.is_dir():
                    dirs.append(entry.name)
                else:
                    files.append(entry.name)
            except Exception as e:
                logger.warning(f"处理条目 {entry.name} 时出错: {e}")
                continue

        yield top, dirs, files

        # 并行处理子目录
        if dirs:
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                # 提交子目录任务
                future_to_path = {}
                for dirname in dirs:
                    new_path = os.path.join(top, dirname).replace('/', '\\')
                    future = executor.submit(self._walk_single_dir, new_path)
                    future_to_path[future] = new_path

                # 处理完成的任务
                for future in as_completed(future_to_path):
                    try:
                        results = future.result()
                        if results:
                            for result in results:
                                yield result
                    except Exception as e:
                        path = future_to_path[future]
                        logger.error(f"并行遍历 {path} 时出错: {e}")

    def _walk_single_dir(self, path: str) -> List[Tuple[str, List[str], List[str]]]:
        """遍历单个目录（用于并行处理）"""
        results = []
        try:
            for item in self.smb_walk(path):
                results.append(item)
        except Exception as e:
            logger.error(f"遍历目录 {path} 时出错: {e}")
        return results

    def get_file_stat(self, path: str) -> Optional[dict]:
        """
        获取文件状态信息
        
        Args:
            path: 文件路径
            
        Returns:
            文件状态字典，失败返回 None
        """
        try:
            file_stat = self._retry_operation(
                stat,
                path,
                username=self.username,
                password=self.password,
                port=self.port
            )
            
            return {
                'st_size': file_stat.st_size,
                'st_mtime': file_stat.st_mtime,
                'st_ctime': file_stat.st_ctime,
                'st_atime': file_stat.st_atime,
                'st_mode': file_stat.st_mode,
            }
        except Exception as e:
            logger.error(f"获取文件状态失败 {path}: {e}")
            return None

    def list_directory(self, path: str) -> Tuple[List[str], List[str]]:
        """
        列出目录内容
        
        Args:
            path: 目录路径
            
        Returns:
            (dirs, files)
        """
        try:
            items = self._retry_operation(
                listdir,
                path,
                username=self.username,
                password=self.password,
                port=self.port
            )
            
            dirs = []
            files = []
            
            for item in items:
                if item not in self.system_dirs:
                    full_path = os.path.join(path, item).replace('/', '\\')
                    try:
                        item_stat = self._retry_operation(
                            stat,
                            full_path,
                            username=self.username,
                            password=self.password,
                            port=self.port
                        )
                        
                        if item_stat.st_mode & 0o040000:  # 检查是否为目录
                            dirs.append(item)
                        else:
                            files.append(item)
                    except Exception:
                        # 如果无法获取状态，假设为文件
                        files.append(item)
            
            return dirs, files
            
        except Exception as e:
            logger.error(f"列出目录失败 {path}: {e}")
            return [], []

    def exists(self, path: str) -> bool:
        """检查路径是否存在"""
        try:
            self._retry_operation(
                stat,
                path,
                username=self.username,
                password=self.password,
                port=self.port
            )
            return True
        except:
            return False

    def is_directory(self, path: str) -> bool:
        """检查是否为目录"""
        try:
            file_stat = self._retry_operation(
                stat,
                path,
                username=self.username,
                password=self.password,
                port=self.port
            )
            return bool(file_stat.st_mode & 0o040000)  # 检查目录标志
        except:
            return False

    def get_root_path(self) -> str:
        """获取 SMB 根路径"""
        return self.root_path

# 全局 SMB 客户端实例
smb_client = SMBClient()