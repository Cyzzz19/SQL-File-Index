# test_smb_walk.py
import os
from modules.file_accessor import get_file_accessor
from modules.config import USE_SMB

def test_walk():
    # 测试路径 - 请根据实际情况修改
    test_path = r"\\192.168.1.2\remote_backup"  # 或者你的SMB路径
    
    print(f"测试路径: {test_path}")
    print(f"使用SMB: {USE_SMB}")
    
    # 获取文件访问器
    accessor = get_file_accessor(USE_SMB)
    
    # 检查路径是否存在
    if not accessor.exists(test_path):
        print(f"❌ 路径不存在: {test_path}")
        return
    
    print(f"✅ 路径存在: {test_path}")
    
    # 测试单层listdir
    print("\n--- 测试 listdir ---")
    try:
        items = accessor.listdir(test_path)
        print(f"目录内容数量: {len(items)}")
        dirs = []
        files = []
        
        for item in items:
            item_path = os.path.join(test_path, item).replace('/', '\\')
            if accessor.is_dir(item_path):
                dirs.append(item)
            else:
                files.append(item)
        
        print(f"目录数: {len(dirs)}")
        print(f"文件数: {len(files)}")
        print(f"前10个目录: {dirs[:10]}")
        print(f"前10个文件: {files[:10]}")
        
    except Exception as e:
        print(f"❌ listdir测试失败: {e}")
        import traceback
        traceback.print_exc()
    
    # 测试walk
    print("\n--- 测试 walk ---")
    total_dirs = 0
    total_files = 0
    levels_tested = 0
    
    try:
        for root, dirs, files in accessor.walk(test_path):
            level_dirs = len(dirs)
            level_files = len(files)
            total_dirs += level_dirs
            total_files += level_files
            levels_tested += 1
            
            print(f"路径: {root}")
            print(f"  子目录数: {level_dirs}, 文件数: {level_files}")
            if files:
                print(f"  前5个文件: {files[:5]}")
            if dirs:
                print(f"  前5个子目录: {dirs[:5]}")
            
            # 只测试前几层避免输出过多
            if levels_tested >= 3:
                break
        
        print(f"\n总计扫描 - 目录: {total_dirs}, 文件: {total_files}, 层级: {levels_tested}")
        
    except Exception as e:
        print(f"❌ walk测试失败: {e}")
        import traceback
        traceback.print_exc()

def test_specific_path():
    # 测试具体路径
    specific_path = r"\\192.168.1.2\Download\panDownload"  # 修改为实际存在的路径
    
    print(f"\n--- 测试具体路径: {specific_path} ---")
    accessor = get_file_accessor(USE_SMB)
    
    if accessor.exists(specific_path):
        print("路径存在")
        print(f"is_dir: {accessor.is_dir(specific_path)}")
        print(f"is_file: {accessor.is_file(specific_path)}")
        
        try:
            items = accessor.listdir(specific_path)
            print(f"内容数量: {len(items)}")
            for i, item in enumerate(items):
                if i >= 10:  # 只显示前10个
                    print("...")
                    break
                item_path = os.path.join(specific_path, item).replace('/', '\\')
                is_dir = accessor.is_dir(item_path)
                print(f"  {item} - {'目录' if is_dir else '文件'}")
        except Exception as e:
            print(f"读取目录失败: {e}")
            import traceback
            traceback.print_exc()
    else:
        print("路径不存在")

if __name__ == "__main__":
    test_walk()
    test_specific_path()