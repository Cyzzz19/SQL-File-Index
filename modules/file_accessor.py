# modules/file_accessor.py
import os
import time
import hashlib
import mimetypes
from pathlib import Path
from abc import ABC, abstractmethod
from typing import Generator, Tuple, List, Optional
from .config import SMB_CONFIG, SYSTEM_DIRS

class FileAccessInterface(ABC):
    """文件访问接口抽象类"""
    
    @abstractmethod
    def walk(self, top: str) -> Generator[Tuple[str, List[str], List[str]], None, None]:
        """模拟os.walk的接口"""
        pass
    
    @abstractmethod
    def is_dir(self, path: str) -> bool:
        """检查是否为目录"""
        pass
    
    @abstractmethod
    def is_file(self, path: str) -> bool:
        """检查是否为文件"""
        pass
    
    @abstractmethod
    def exists(self, path: str) -> bool:
        """检查路径是否存在"""
        pass
    
    @abstractmethod
    def stat(self, path: str):
        """获取文件状态"""
        pass
    
    @abstractmethod
    def open(self, path: str, mode: str = 'r', **kwargs):
        """打开文件"""
        pass
    
    @abstractmethod
    def listdir(self, path: str) -> List[str]:
        """列出目录内容"""
        pass


class LocalFileAccessor(FileAccessInterface):
    """本地文件访问实现"""
    
    def walk(self, top: str) -> Generator[Tuple[str, List[str], List[str]], None, None]:
        for root, dirs, files in os.walk(top):
            # 过滤系统路径
            dirs[:] = [d for d in dirs if not any(sys_dir.lower() in os.path.join(root, d).lower() for sys_dir in SYSTEM_DIRS)]
            yield root, dirs, files
    
    def is_dir(self, path: str) -> bool:
        return os.path.isdir(path)
    
    def is_file(self, path: str) -> bool:
        return os.path.isfile(path)
    
    def exists(self, path: str) -> bool:
        return os.path.exists(path)
    
    def stat(self, path: str):
        return os.stat(path)
    
    def open(self, path: str, mode: str = 'r', **kwargs):
        return open(path, mode, **kwargs)
    
    def listdir(self, path: str) -> List[str]:
        return os.listdir(path)


class SMBFileAccessor(FileAccessInterface):
    """SMB文件访问实现"""
    
    def __init__(self, server: str = None, share: str = None, username: str = None, 
                 password: str = None, port: int = None):
        try:
            from smbclient import scandir, stat, listdir
            self.scandir = scandir
            self.stat_func = stat
            self.listdir_func = listdir
        except ImportError:
            raise ImportError("smbclient module is required for SMB access")
        
        self.server = server or SMB_CONFIG['server']
        self.share = share or SMB_CONFIG['share']
        self.username = username or SMB_CONFIG['username']
        self.password = password or SMB_CONFIG['password']
        self.port = port or SMB_CONFIG['port']
        self.timeout = SMB_CONFIG.get('timeout', 30)
        self.max_retries = SMB_CONFIG.get('max_retries', 3)
        self.system_dirs = [d.lower() for d in SYSTEM_DIRS]
    
    def _normalize_path(self, path: str) -> str:
        """标准化SMB路径"""
        normalized = path.replace('/', '\\')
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
                if attempt < self.max_retries - 1:
                    time.sleep(2 ** attempt)
                continue
        
        raise last_exception
    
    def walk(self, top: str) -> Generator[Tuple[str, List[str], List[str]], None, None]:
        """SMB递归遍历实现 - 简化版本"""
        top = self._normalize_path(top)
        
        try:
            entries = self._retry_operation(
                self.scandir,
                top,
                username=self.username,
                password=self.password,
                port=self.port
            )
        except Exception as e:
            return

        dirs = []
        files = []

        # 分类目录和文件，移除系统目录过滤逻辑
        for entry in entries:
            try:
                if entry.name in ('.', '..'):  # 跳过特殊目录
                    continue
                
                if entry.is_dir(follow_symlinks=False):
                    dirs.append(entry.name)
                else:
                    files.append(entry.name)  # 确保所有文件都被添加
            except Exception:
                continue

        yield top, dirs, files

        # 递归遍历子目录
        for dirname in dirs:
            new_path = os.path.join(top, dirname).replace('/', '\\')
            try:
                yield from self.walk(new_path)
            except Exception:
                continue
            
    def is_dir(self, path: str) -> bool:
        try:
            from smbclient import stat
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
    
    def is_file(self, path: str) -> bool:
        return not self.is_dir(path) and self.exists(path)
    
    def exists(self, path: str) -> bool:
        try:
            from smbclient import stat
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
    
    def stat(self, path: str):
        from smbclient import stat
        return self._retry_operation(
            stat,
            path,
            username=self.username,
            password=self.password,
            port=self.port
        )
    
    def open(self, path: str, mode: str = 'r', **kwargs):
        from smbclient import open_file
        return open_file(
            path,
            mode=mode,
            username=self.username,
            password=self.password,
            port=self.port,
            **kwargs
        )
    
    def listdir(self, path: str) -> List[str]:
        try:
            items = self._retry_operation(
                self.listdir_func,
                path,
                username=self.username,
                password=self.password,
                port=self.port
            )
            # 过滤系统目录
            return [item for item in items if item.lower() not in self.system_dirs]
        except Exception:
            return []


def get_file_accessor(use_smb: bool) -> FileAccessInterface:
    """根据配置返回相应的文件访问器"""
    if use_smb:
        return SMBFileAccessor()
    else:
        return LocalFileAccessor()