#main.py
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm
import torch

# 从modules子文件夹导入所有需要的函数和类
from modules.config import ROOT_DIR, MAX_WORKERS, USE_SMB
from modules.database import db_manager
from modules.file_utils import normalize_path
from modules.thumbnail_generator import thumbnail_generator
from modules.file_processor import file_processor
from modules.directory_manager import DirectoryManager

def main():
    directory_manager = DirectoryManager(ROOT_DIR)
    
    print(f"📁 扫描目录: {ROOT_DIR}")
    
    # 构建分层任务
    level_dict = directory_manager.build_task_hierarchy()
    total_items = sum(len(paths) for paths in level_dict.values())
    
    print(f"📊 总计处理: {total_items} 项（按深度分层）")
    print(f"⚙️  线程数: {MAX_WORKERS}")
    if USE_SMB:
        print(f"🌐 使用 SMB 模式")
    else:
        print(f"📁 使用本地文件系统模式")
    
    if torch.cuda.is_available():
        print(f"⚡ PyTorch CUDA 已启用 (GPU: {torch.cuda.get_device_name()})")
    
    # 多线程处理逻辑...
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        sorted_depths = sorted(level_dict.keys())
        for depth in sorted_depths:
            current_level_tasks = level_dict[depth]
            
            future_to_path = {}
            for path in current_level_tasks:
                # 根据是否使用 SMB 来处理路径
                if USE_SMB:
                    # SMB 模式下，路径已经是完整 SMB 路径格式
                    parent_path = os.path.dirname(path)
                    normalized_parent = normalize_path(parent_path)
                    normalized_path = normalize_path(path)
                else:
                    # 本地文件系统模式
                    parent_path = os.path.dirname(path)
                    normalized_parent = normalize_path(parent_path)
                    normalized_path = normalize_path(path)
                
                if normalized_path == normalize_path(ROOT_DIR):
                    parent_id = None
                else:
                    parent_id = directory_manager.path_to_id.get(normalized_parent)
                
                future = executor.submit(file_processor.process_file, path, parent_id)
                future_to_path[future] = path
            
            with tqdm(total=len(current_level_tasks), desc=f"处理深度 {depth}", unit="项") as pbar:
                for future in as_completed(future_to_path):
                    path = future_to_path[future]
                    file_path, inserted_id, result = future.result()
                    
                    if result is True:
                        normalized_path = normalize_path(file_path)
                        directory_manager.path_to_id[normalized_path] = inserted_id
                        # 根据是否使用 SMB 来显示路径名
                        if USE_SMB:
                            # 对于 SMB 路径，只显示文件名
                            display_name = os.path.basename(file_path)
                        else:
                            display_name = os.path.basename(file_path)[:20]
                        
                        pbar.set_postfix({"当前": display_name})
                    else:
                        print(f"\n❌ {file_path}: {result}")
                    pbar.update(1)

    print("\n✅ 全部数据已存入 MySQL！")

if __name__ == "__main__":
    main()