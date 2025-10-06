import os
import time
import hashlib
from .file_utils import normalize_path, compute_file_hash, get_path_prefix, get_file_mime_type, get_file_extension
from .database import db_manager
from .thumbnail_generator import thumbnail_generator
from .file_accessor import get_file_accessor
from .config import USE_SMB, MAX_SIZE

class FileProcessor:
    def __init__(self, text_preview_length=200):
        self.text_preview_length = text_preview_length
        self.file_accessor = get_file_accessor(USE_SMB)
    
    def process_file(self, file_path, parent_id=None):
        """处理单个文件"""
        try:
            name = os.path.basename(file_path)
            normalized_path = normalize_path(file_path)
            name_hash = hashlib.sha256(name.encode()).hexdigest()
            full_path_hash = hashlib.sha256(normalized_path.encode()).hexdigest()
            path_prefix = get_path_prefix(normalized_path)
            
            # 使用文件访问器判断是否为目录
            is_dir = self.file_accessor.is_dir(file_path)
            stat_info = self.file_accessor.stat(file_path)
            mime_type = get_file_mime_type(file_path)
            ext = get_file_extension(file_path)  # 限制扩展名长度
            
            if is_dir:
                dir_sig = f"{normalized_path}:{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat_info.st_mtime))}".encode()
                content_hash = hashlib.sha256(dir_sig).hexdigest()
                text_preview = thumbnail_blob = None
            else:
                # 检查文件大小和类型
                file_size = stat_info.st_size
                # 检查是否为多媒体文件
                is_media = any(mime_type.startswith(t) for t in ['image/', 'video/', 'audio/'])
                is_pic = any(mime_type.startswith(t) for t in ['image/'])
                if is_pic:
                    pass
                if file_size > MAX_SIZE:  # 100MB
                    content_hash = None  # 超过100MB的非多媒体文件哈希值设为null
                    text_preview = None
                    thumbnail_blob = None
                else:
                    content_hash = compute_file_hash(file_path, file_accessor=self.file_accessor)
                    text_preview = self._get_text_preview(file_path, mime_type)
                    thumbnail_blob = thumbnail_generator.generate_thumbnail_blob(file_path, mime_type)

            # 构建文件数据字典
            file_data = {
                'name_hash': name_hash,
                'path_prefix': path_prefix,
                'full_path_hash': full_path_hash,
                'name': name,
                'normalized_path': normalized_path,
                'parent_id': parent_id,
                'is_directory': is_dir,
                'size': stat_info.st_size if not is_dir else 0,
                'created_at': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat_info.st_ctime)),
                'modified_at': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat_info.st_mtime)),
                'accessed_at': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat_info.st_atime)),
                'mime_type': mime_type,
                'extension': ext,
                'permissions': oct(stat_info.st_mode)[-3:] if os.name != 'nt' else '000',
                'owner': str(getattr(stat_info, 'st_uid', 'unknown')),
                'inode': getattr(stat_info, 'st_ino', None),
                'device_id': getattr(stat_info, 'st_dev', None),
                'content_hash': content_hash,
                'text_preview': text_preview,
                'thumbnail': thumbnail_blob
            }
            
            inserted_id = db_manager.insert_or_update_file(file_data)
            return file_path, inserted_id, True
        except Exception as e:
            return file_path, None, f"错误: {e}"
    
    def _get_text_preview(self, file_path, mime_type):
        """获取文本预览"""
        text_types = ['text/', 'application/json', 'application/xml', 'application/javascript']
        if any(mime_type.startswith(t) for t in text_types):
            try:
                with self.file_accessor.open(file_path, 'r', encoding='utf-8') as f:
                    return f.read(self.text_preview_length)
            except:
                pass
        return None

# 全局文件处理器实例
file_processor = FileProcessor()