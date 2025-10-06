import os
import time
import hashlib
import mimetypes
from .config import SYSTEM_DIRS
from .file_accessor import get_file_accessor

def normalize_path(path):
    """统一路径格式（Windows 路径标准化）"""
    return os.path.normpath(path).replace('\\', '/')

def is_system_path(path):
    """判断是否为系统路径（跳过）"""
    path_parts = path.lower().split('/')
    for part in path_parts:
        if part in [d.lower() for d in SYSTEM_DIRS]:
            return True
    return False

def compute_file_hash(file_path, chunk_size=8192, file_accessor=None):
    """计算文件 SHA256"""
    hash_sha256 = hashlib.sha256()
    try:
        # 如果提供了file_accessor，使用它来打开文件
        if file_accessor:
            with file_accessor.open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(chunk_size), b""):
                    hash_sha256.update(chunk)
        else:
            # 默认使用本地文件访问
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(chunk_size), b""):
                    hash_sha256.update(chunk)
        return hash_sha256.hexdigest()
    except (OSError, IOError):
        return None

def get_path_prefix(path, length=100):
    """获取路径前缀（用于索引）"""
    if len(path) <= length:
        return path
    return path[:length]

def get_file_mime_type(file_path):
    """获取文件 MIME 类型"""
    mime_type, _ = mimetypes.guess_type(file_path)
    return mime_type or 'application/octet-stream'

def get_file_extension(file_path):
    """获取文件扩展名"""
    _, ext = os.path.splitext(file_path)
    # 只保留扩展名部分，限制长度为50，防止过长扩展名
    return ext.lower()[:50] if ext else ''