import os
import time
import mimetypes
import mysql.connector
from pathlib import Path

# ======================
# 配置区（请按需修改）
# ======================
DB_CONFIG = {
    'user': 'root',
    'password': '123456',  # ←←← 改成你的 MySQL 密码
    'host': 'localhost',
    'database': 'file_index',
    'charset': 'utf8mb4'  # 确保支持中文
}

# ←←← 改成你要扫描的目录（支持中文路径）
ROOT_DIR = r"C:\temp\test_dir"          # Linux/macOS 示例
# ROOT_DIR = r"C:\temp\test_dir"     # Windows 示例（注意 raw string）

MAX_PATH_LENGTH = 500  # 必须 <= 500，与数据库字段一致

# ======================
# 工具函数
# ======================
def get_file_info(file_path: str):
    """获取文件/目录的元数据"""
    try:
        stat = os.stat(file_path)
        mime_type, _ = mimetypes.guess_type(file_path)
        
        # 处理 owner（Windows 没有 st_uid）
        owner = str(stat.st_uid) if os.name != 'nt' else 'unknown'
        
        # 处理权限（Windows 无权限概念）
        if os.name != 'nt':
            permissions = oct(stat.st_mode)[-3:]
        else:
            permissions = '000'

        return {
            'path': file_path,
            'name': os.path.basename(file_path),
            'parent_path': str(Path(file_path).parent),
            'is_directory': os.path.isdir(file_path),
            'size': stat.st_size if os.path.isfile(file_path) else 0,
            'created_at': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat.st_ctime)),
            'modified_at': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat.st_mtime)),
            'permissions': permissions,
            'owner': owner,
            'mime_type': mime_type or 'unknown'
        }
    except (OSError, ValueError) as e:
        print(f"⚠️ 无法读取 {file_path}: {e}")
        return None

def insert_file(cursor, info):
    """插入或更新文件记录"""
    query = """
    INSERT INTO file_metadata 
    (path, name, parent_path, is_directory, size, created_at, modified_at, permissions, owner, mime_type)
    VALUES (%(path)s, %(name)s, %(parent_path)s, %(is_directory)s, %(size)s, 
            %(created_at)s, %(modified_at)s, %(permissions)s, %(owner)s, %(mime_type)s)
    ON DUPLICATE KEY UPDATE
        size = VALUES(size),
        modified_at = VALUES(modified_at)
    """
    cursor.execute(query, info)

# ======================
# 主程序
# ======================
def main():
    conn = None
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        print(f"✅ 连接数据库成功，开始扫描目录: {ROOT_DIR}")

        scanned = 0
        skipped = 0

        for root, dirs, files in os.walk(ROOT_DIR):
            if scanned % 1000 == 0:
                print(scanned)
            # 检查路径长度
            if len(root) > MAX_PATH_LENGTH:
                print(f"⏭️ 跳过超长目录: {root} ({len(root)} 字符)")
                skipped += 1
                continue

            # 插入当前目录
            dir_info = get_file_info(root)
            if dir_info:
                dir_info['is_directory'] = True
                dir_info['size'] = 0
                insert_file(cursor, dir_info)
                scanned += 1

            # 插入文件
            for filename in files:
                file_path = os.path.join(root, filename)
                if len(file_path) > MAX_PATH_LENGTH:
                    print(f"⏭️ 跳过超长文件: {file_path} ({len(file_path)} 字符)")
                    skipped += 1
                    continue

                file_info = get_file_info(file_path)
                if file_info:
                    insert_file(cursor, file_info)
                    scanned += 1

        conn.commit()
        print(f"\n🎉 扫描完成！")
        print(f"  ✅ 成功写入: {scanned} 项")
        print(f"  ⏭️ 跳过超长路径: {skipped} 项")

    except mysql.connector.Error as e:
        print(f"❌ 数据库错误: {e}")
    except Exception as e:
        print(f"❌ 未知错误: {e}")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()
            print("🔌 数据库连接已关闭")

if __name__ == "__main__":
    main()