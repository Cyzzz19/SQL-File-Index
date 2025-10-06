# verify_db_test.py
import os
import time
import hashlib
import random
import string
from modules.database import db_manager
import mysql.connector
from modules.config import DB_CONFIG

def test_db_connection():
    """测试数据库连接"""
    print("🔍 测试数据库连接...")
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # 查看当前数据库
        cursor.execute("SELECT DATABASE();")
        current_db = cursor.fetchone()[0]
        print(f"✅ 当前数据库: {current_db}")
        
        # 查看表是否存在
        cursor.execute("SHOW TABLES LIKE 'file_metadata';")
        table_exists = cursor.fetchone()
        if table_exists:
            print("✅ 表 file_metadata 存在")
        else:
            print("❌ 表 file_metadata 不存在")
        
        cursor.close()
        conn.close()
        return True
    except Exception as e:
        print(f"❌ 数据库连接失败: {e}")
        return False

def generate_random_file_data():
    """生成随机文件数据"""
    file_name = f"test_{generate_random_string(8)}.txt"
    content = f"This is test content {generate_random_string(20)}"
    
    # 创建临时文件
    temp_path = f"./temp_{file_name}"
    with open(temp_path, 'w', encoding='utf-8') as f:
        f.write(content)
    
    # 准备文件数据
    name = os.path.basename(temp_path)
    normalized_path = os.path.normpath(temp_path).replace('\\', '/')
    name_hash = hashlib.sha256(name.encode()).hexdigest()
    full_path_hash = hashlib.sha256(normalized_path.encode()).hexdigest()
    path_prefix = normalized_path[:50] if len(normalized_path) > 50 else normalized_path
    
    stat = os.stat(temp_path)
    mime_type = 'text/plain'
    ext = '.txt'
    
    file_data = {
        'name_hash': name_hash,
        'path_prefix': path_prefix,
        'full_path_hash': full_path_hash,
        'name': name,
        'normalized_path': normalized_path,
        'parent_id': None,
        'is_directory': False,
        'size': stat.st_size,
        'created_at': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat.st_ctime)),
        'modified_at': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat.st_mtime)),
        'accessed_at': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat.st_atime)),
        'mime_type': mime_type,
        'extension': ext,
        'permissions': oct(stat.st_mode)[-3:] if os.name != 'nt' else '000',
        'owner': str(stat.st_uid) if os.name != 'nt' else 'unknown',
        'inode': getattr(stat, 'st_ino', None),
        'device_id': getattr(stat, 'st_dev', None),
        'content_hash': hashlib.sha256(content.encode()).hexdigest(),
        'text_preview': content[:200],
        'thumbnail': None
    }
    
    os.remove(temp_path)
    return file_data

def generate_random_string(length=10):
    """生成随机字符串"""
    return ''.join(random.choices(string.ascii_letters + string.digits, k=length))

def direct_insert_test():
    """直接使用MySQL连接插入测试"""
    print("\n🔍 直接数据库插入测试...")
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # 创建表（如果不存在）
        create_table_sql = """
        CREATE TABLE IF NOT EXISTS file_metadata (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name_hash VARCHAR(64) NOT NULL,
            path_prefix VARCHAR(100) NOT NULL,
            full_path_hash VARCHAR(64) UNIQUE NOT NULL,
            name VARCHAR(255) NOT NULL,
            normalized_path TEXT NOT NULL,
            parent_id INT NULL,
            is_directory BOOLEAN NOT NULL,
            size BIGINT,
            created_at DATETIME,
            modified_at DATETIME,
            accessed_at DATETIME,
            mime_type VARCHAR(100),
            extension VARCHAR(20),
            permissions VARCHAR(10),
            owner VARCHAR(50),
            inode BIGINT,
            device_id INT,
            content_hash VARCHAR(64),
            text_preview TEXT,
            thumbnail LONGBLOB
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        """
        cursor.execute(create_table_sql)
        conn.commit()
        
        # 插入测试数据
        test_name = f"direct_test_{generate_random_string(8)}.txt"
        test_content = f"Direct test content {generate_random_string(20)}"
        
        name_hash = hashlib.sha256(test_name.encode()).hexdigest()
        normalized_path = f"C:/test/{test_name}"
        full_path_hash = hashlib.sha256(normalized_path.encode()).hexdigest()
        path_prefix = normalized_path[:50]
        
        insert_query = """
        INSERT INTO file_metadata 
        (name_hash, path_prefix, full_path_hash, name, normalized_path, parent_id, is_directory, 
         size, created_at, modified_at, accessed_at, mime_type, extension,
         permissions, owner, inode, device_id, content_hash, text_preview, thumbnail)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        
        cursor.execute(insert_query, (
            name_hash, path_prefix, full_path_hash, test_name, normalized_path, 
            None, False, len(test_content), time.strftime('%Y-%m-%d %H:%M:%S'),
            time.strftime('%Y-%m-%d %H:%M:%S'), time.strftime('%Y-%m-%d %H:%M:%S'),
            'text/plain', '.txt', '000', 'test', None, None,
            hashlib.sha256(test_content.encode()).hexdigest(), test_content[:200], None
        ))
        
        inserted_id = cursor.lastrowid
        conn.commit()
        
        print(f"✅ 直接插入成功！ID: {inserted_id}")
        
        # 验证插入
        cursor.execute("SELECT COUNT(*) FROM file_metadata")
        total_count = cursor.fetchone()[0]
        print(f"📊 总记录数: {total_count}")
        
        # 查看最新记录
        cursor.execute("SELECT id, name, size FROM file_metadata ORDER BY id DESC LIMIT 1")
        latest_record = cursor.fetchone()
        if latest_record:
            print(f"📋 最新记录: ID={latest_record[0]}, Name={latest_record[1]}, Size={latest_record[2]}")
        
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ 直接插入失败: {e}")
        return False

def check_existing_data():
    """检查现有数据"""
    print("\n🔍 检查现有数据...")
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # 检查表是否存在及记录数
        cursor.execute("SELECT COUNT(*) FROM file_metadata")
        count = cursor.fetchone()[0]
        print(f"📊 file_metadata 表记录数: {count}")
        
        if count > 0:
            # 显示前几条记录
            cursor.execute("SELECT id, name, size, normalized_path FROM file_metadata LIMIT 5")
            records = cursor.fetchall()
            print("📋 前5条记录:")
            for record in records:
                print(f"   ID: {record[0]}, Name: {record[1]}, Size: {record[2]}, Path: {record[3][:50]}...")
        
        cursor.close()
        conn.close()
        return True
    except Exception as e:
        print(f"❌ 检查现有数据失败: {e}")
        return False

def run_comprehensive_test():
    """运行综合测试"""
    print("🧪 综合数据库测试开始...")
    print("="*60)
    
    # 1. 测试连接
    if not test_db_connection():
        return False
    
    # 2. 检查现有数据
    check_existing_data()
    
    # 3. 直接插入测试
    direct_insert_test()
    
    # 4. 再次检查数据
    check_existing_data()
    
    print("\n" + "="*60)
    print("📋 你可以在MySQL控制台执行以下命令:")
    print("USE smart_file_index;")
    print("SELECT COUNT(*) FROM file_metadata;")
    print("SELECT * FROM file_metadata ORDER BY id DESC LIMIT 10;")
    print("SHOW CREATE TABLE file_metadata;")
    print("="*60)
    
    return True

if __name__ == "__main__":
    run_comprehensive_test()