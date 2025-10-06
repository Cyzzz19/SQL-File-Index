import os
from collections import defaultdict
from .file_utils import normalize_path, is_system_path
from .file_processor import file_processor
from .file_accessor import get_file_accessor
from .config import USE_SMB, SYSTEM_DIRS

class DirectoryManager:
    def __init__(self, root_dir):
        self.root_dir = root_dir
        self.path_to_id = {}
        self.file_accessor = get_file_accessor(USE_SMB)
        
        # 根据 USE_SMB 设置 SMB 路径
        if USE_SMB:
            if not root_dir.startswith('\\\\'):
                from config import SMB_CONFIG
                server = SMB_CONFIG['server']
                share = SMB_CONFIG['share']
                clean_path = root_dir.lstrip('/\\')
                self.smb_root_dir = f"\\\\{server}\\{share}\\{clean_path}".replace('/', '\\')
            else:
                self.smb_root_dir = root_dir.replace('/', '\\')
        else:
            self.smb_root_dir = root_dir

    def build_task_hierarchy(self):
        """构建分层任务列表"""
        level_dict = defaultdict(list)
        
        # 使用抽象的文件访问器
        for root, dirs, files in self.file_accessor.walk(self.smb_root_dir if USE_SMB else self.root_dir):
            # 计算目录深度（相对于根路径）
            if USE_SMB:
                depth = root.replace(self.smb_root_dir, '').replace('\\', '/').count('/')
            else:
                depth = root.replace(self.root_dir, '').count(os.sep)
            
            # 添加当前目录
            level_dict[depth].append(root)
            
            # 调试输出 - 检查files是否为空
            print(f"路径: {root}, 文件数: {len(files)}, 目录数: {len(dirs)}")
            if files:
                print(f"  文件列表: {files[:5]}...")  # 显示前5个文件
            
            # 添加文件（文件深度比所在目录深1）
            for f in files:  # 确保files列表被处理
                file_path = os.path.join(root, f).replace('/', '\\') if USE_SMB else os.path.join(root, f)
                
                # 使用 SYSTEM_DIRS 进行系统路径检查
                should_skip = False
                if USE_SMB:
                    # SMB 路径检查 - 不对文件路径进行系统目录过滤，只对目录过滤
                    pass  # 文件不进行系统路径过滤
                else:
                    # 本地路径检查
                    if is_system_path(file_path):
                        should_skip = True
                
                if not should_skip:
                    level_dict[depth + 1].append(file_path)  # 文件深度+1
        
        # 调试输出
        print("层级字典内容:")
        for depth, items in sorted(level_dict.items()):
            dirs_count = sum(1 for item in items if self.file_accessor.is_dir(item))
            files_count = len(items) - dirs_count
            print(f"  深度 {depth}: {len(items)} 项 (目录: {dirs_count}, 文件: {files_count})")
        
        return level_dict
        

    def get_or_create_parent_id(self, parent_path):
        """获取或创建父目录ID"""
        normalized_parent = normalize_path(parent_path)
        
        if normalized_parent == normalize_path(self.root_dir):
            return None  # 根目录的parent_id为NULL
        
        if normalized_parent in self.path_to_id:
            return self.path_to_id[normalized_parent]
        
        # 如果父目录ID不存在，递归创建
        grand_parent_path = os.path.dirname(parent_path)
        grand_parent_id = self.get_or_create_parent_id(grand_parent_path)
        
        # 处理父目录
        result = file_processor.process_file(parent_path, grand_parent_id)
        if result[2] is True:
            self.path_to_id[normalized_parent] = result[1]
            return result[1]
        else:
            raise Exception(f"无法创建父目录: {parent_path}")

    def process_directory_level(self, level_paths):
        """处理指定层级的所有路径"""
        results = []
        for path in level_paths:
            parent_path = os.path.dirname(path)
            normalized_parent = normalize_path(parent_path)
            normalized_path = normalize_path(path)
            
            if normalized_path == normalize_path(self.root_dir):
                parent_id = None  # 根目录
            else:
                parent_id = self.path_to_id.get(normalized_parent)
            
            result = file_processor.process_file(path, parent_id)
            if result[2] is True:
                self.path_to_id[normalized_path] = result[1]
            results.append(result)
        
        return results

# 全局目录管理器实例
directory_manager = None