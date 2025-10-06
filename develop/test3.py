import os
import time
import mimetypes
import hashlib
import io
import mysql.connector
from pathlib import Path

# 配置
DB_CONFIG = {
    'user': 'root',
    'password': '123456',
    'host': 'localhost',
    'database': 'smart_file_index',
    'charset': 'utf8mb4'
}

# 使用测试目录
ROOT_DIR = r"D:\test"  # ← 小目录测试
MAX_WORKERS = 2  # 减少线程数便于调试

def normalize_path(path):
    """统一路径格式（Windows 路径标准化）"""
    return os.path.normpath(path).replace('\\', '/')

def compute_file_hash(file_path, chunk_size=8192):
    """计算文件 SHA256"""
    hash_sha256 = hashlib.sha256()
    try:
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

def generate_generic_icon(ext):
    """生成带扩展名的通用图标"""
    from PIL import Image, ImageDraw
    color_map = {
        '.pdf': (220, 50, 50),
        '.doc': (70, 130, 180),
        '.docx': (70, 130, 180),
        '.xls': (50, 180, 50),
        '.xlsx': (50, 180, 50),
        '.zip': (180, 120, 50),
        '.rar': (180, 120, 50),
        '.exe': (180, 50, 50),
        '.txt': (100, 100, 100),
        '.log': (80, 80, 80),
    }
    bg_color = color_map.get(ext, (150, 150, 150))
    
    img = Image.new('RGB', (128, 128), color=bg_color)
    draw = ImageDraw.Draw(img)
    try:
        from PIL import ImageFont
        font = ImageFont.load_default()
        draw.text((10, 50), ext.upper(), fill=(255, 255, 255), font=font)
    except:
        draw.text((10, 50), ext.upper(), fill=(255, 255, 255))
    
    buf = io.BytesIO()
    img.save(buf, 'JPEG', quality=85)
    return buf.getvalue()

def generate_thumbnail_blob(file_path, mime_type):
    """为任意文件生成缩略图"""
    try:
        # 文本文件：渲染为图片
        if mime_type.startswith('text/') or mime_type in [
            'application/json', 'application/xml', 'application/javascript'
        ]:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    lines = [f.readline().rstrip('\n') for _ in range(5)]
                text = '\n'.join(lines)
                
                from PIL import Image, ImageDraw, ImageFont
                img = Image.new('RGB', (128, 128), color=(240, 240, 240))
                draw = ImageDraw.Draw(img)
                y = 5
                for line in lines:
                    draw.text((5, y), line[:20], fill=(0, 0, 0))
                    y += 20
                    if y > 120:
                        break
                buf = io.BytesIO()
                img.save(buf, 'JPEG', quality=85)
                return buf.getvalue()
            except Exception:
                pass

        # 通用图标
        _, ext = os.path.splitext(file_path)
        return generate_generic_icon(ext.lower())

    except Exception as e:
        print(f"缩略图生成失败: {e}")
        return None

def main():
    print(f"📁 扫描目录: {ROOT_DIR}")
    
    # 检查数据库连接
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        print("✅ 数据库连接正常")
    except Exception as e:
        print(f"❌ 数据库连接失败: {e}")
        return
    
    path_to_id = {}
    processed_count = 0
    
    # 遍历目录
    for root, dirs, files in os.walk(ROOT_DIR):
        normalized_root = normalize_path(root)
        parent_path = os.path.dirname(normalized_root)
        parent_id = path_to_id.get(parent_path)
        
        # 处理当前目录
        name = os.path.basename(root)
        normalized_path = normalize_path(root)
        name_hash = hashlib.sha256(name.encode()).hexdigest()
        full_path_hash = hashlib.sha256(normalized_path.encode()).hexdigest()
        path_prefix = get_path_prefix(normalized_path)
        
        is_dir = True
        stat = os.stat(root)
        dir_sig = f"{normalized_path}:{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat.st_mtime))}".encode()
        content_hash = hashlib.sha256(dir_sig).hexdigest()
        
        query = """
        INSERT INTO file_metadata 
        (name_hash, path_prefix, full_path_hash, name, normalized_path, parent_id, is_directory, 
         size, created_at, modified_at, accessed_at, mime_type, extension,
         permissions, owner, inode, device_id, content_hash, text_preview, thumbnail)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            size = VALUES(size),
            modified_at = VALUES(modified_at),
            accessed_at = VALUES(accessed_at)
        """
        cursor.execute(query, (
            name_hash, path_prefix, full_path_hash, name, normalized_path, parent_id, is_dir,
            stat.st_size,
            time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat.st_ctime)),
            time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat.st_mtime)),
            time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat.st_atime)),
            'directory', '',  # mime_type, extension
            oct(stat.st_mode)[-3:] if os.name != 'nt' else '000',
            str(stat.st_uid) if os.name != 'nt' else 'unknown',
            getattr(stat, 'st_ino', None),
            getattr(stat, 'st_dev', None),
            content_hash, None, None
        ))
        
        dir_id = cursor.lastrowid or cursor.execute(
            "SELECT id FROM file_metadata WHERE full_path_hash = %s", (full_path_hash,)
        ).fetchone()[0]
        path_to_id[normalized_root] = dir_id
        processed_count += 1
        print(f"📁 处理目录: {root}")
        
        # 处理文件
        for f in files:
            file_path = os.path.join(root, f)
            name = os.path.basename(file_path)
            normalized_path = normalize_path(file_path)
            name_hash = hashlib.sha256(name.encode()).hexdigest()
            full_path_hash = hashlib.sha256(normalized_path.encode()).hexdigest()
            path_prefix = get_path_prefix(normalized_path)
            
            is_dir = False
            stat = os.stat(file_path)
            mime_type, _ = mimetypes.guess_type(file_path)
            mime_type = mime_type or 'application/octet-stream'
            _, ext = os.path.splitext(file_path)
            ext = ext.lower()[:100] if ext else ''
            
            content_hash = compute_file_hash(file_path)
            
            text_preview = None
            text_types = ['text/', 'application/json', 'application/xml', 'application/javascript']
            if any(mime_type.startswith(t) for t in text_types):
                try:
                    with open(file_path, 'r', encoding='utf-8') as ff:
                        text_preview = ff.read(200)
                except:
                    pass
            
            thumbnail_blob = generate_thumbnail_blob(file_path, mime_type)

            query = """
            INSERT INTO file_metadata 
            (name_hash, path_prefix, full_path_hash, name, normalized_path, parent_id, is_directory, 
             size, created_at, modified_at, accessed_at, mime_type, extension,
             permissions, owner, inode, device_id, content_hash, text_preview, thumbnail)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                size = VALUES(size),
                modified_at = VALUES(modified_at),
                accessed_at = VALUES(accessed_at),
                text_preview = VALUES(text_preview),
                thumbnail = VALUES(thumbnail)
            """
            cursor.execute(query, (
                name_hash, path_prefix, full_path_hash, name, normalized_path, dir_id, is_dir,
                stat.st_size,
                time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat.st_ctime)),
                time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat.st_mtime)),
                time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat.st_atime)),
                mime_type, ext,
                oct(stat.st_mode)[-3:] if os.name != 'nt' else '000',
                str(stat.st_uid) if os.name != 'nt' else 'unknown',
                getattr(stat, 'st_ino', None),
                getattr(stat, 'st_dev', None),
                content_hash, text_preview, thumbnail_blob
            ))
            
            processed_count += 1
            print(f"📄 处理文件: {file_path}")

    conn.commit()  # 重要：提交事务
    cursor.close()
    conn.close()
    
    print(f"\n✅ 扫描完成！共处理 {processed_count} 项")
    
    # 验证数据库
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM file_metadata")
        count = cursor.fetchone()[0]
        print(f"📊 数据库中现有记录: {count}")
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"❌ 验证数据库失败: {e}")

if __name__ == "__main__":
    main()