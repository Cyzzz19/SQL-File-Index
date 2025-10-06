import os
import mysql.connector
from PIL import Image
from io import BytesIO

# === 数据库配置 ===
DB_CONFIG = {
    'user': 'root',
    'password': '123456',  # ← 修改为你的 MySQL 密码
    'host': 'localhost',
    'database': 'smart_file_index',
    'charset': 'utf8mb4'
}

# === 配置选项 ===
SAVE_TO_DISK = True          # 是否保存缩略图为文件
SHOW_IMAGE = False           # 是否弹出窗口显示图片（需图形界面）
EXPORT_DIR = "exported_thumbnails"  # 保存目录

if SAVE_TO_DISK:
    os.makedirs(EXPORT_DIR, exist_ok=True)

def main():
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
    except mysql.connector.Error as e:
        print(f"❌ 数据库连接失败: {e}")
        return

    # 查询所有有缩略图的非目录项
    query = """
    SELECT id, name, mime_type, thumbnail 
    FROM file_metadata 
    WHERE is_directory = 0 
      AND thumbnail IS NOT NULL
    ORDER BY id
    """
    
    try:
        cursor.execute(query)
        results = cursor.fetchall()
        
        if not results:
            print("🔍 未找到任何缩略图记录")
            return
        
        print(f"📊 找到 {len(results)} 个缩略图记录")
        
        count = 0
        for (id, name, mime_type, thumbnail_blob) in results:
            count += 1
            print(f"🖼️  处理 #{id}: {name} (类型: {mime_type})")

            if thumbnail_blob is None:
                print(f"   ⚠️  缩略图为空")
                continue

            try:
                # 从 BLOB 重建图片
                image = Image.open(BytesIO(thumbnail_blob))
                
                # 1. 保存到磁盘
                if SAVE_TO_DISK:
                    # 清理文件名（避免非法字符）
                    safe_name = "".join(c if c.isalnum() or c in "._-" else "_" for c in str(name))
                    # 确保文件名不为空
                    if not safe_name:
                        safe_name = f"file_{id}"
                    output_path = os.path.join(EXPORT_DIR, f"{id}_{safe_name}.jpg")
                    
                    # 转换为 RGB 并保存
                    if image.mode in ('RGBA', 'LA', 'P'):
                        image = image.convert("RGB")
                    image.save(output_path, "JPEG", quality=85)
                    print(f"   ✅ 已保存: {output_path}")

                # 2. 显示图片（仅限桌面环境）
                if SHOW_IMAGE:
                    image.show(title=f"{name} (ID: {id})")

            except Exception as e:
                print(f"   ❌ 解码失败: {e}")
                # 可选：保存原始 BLOB 为文件以供调试
                # with open(f"debug_blob_{id}.bin", "wb") as f:
                #     f.write(thumbnail_blob)

        print(f"\n🎉 共处理 {count} 个缩略图。")
        if SAVE_TO_DISK:
            print(f"📁 缩略图已保存至: {os.path.abspath(EXPORT_DIR)}")

    except mysql.connector.Error as e:
        print(f"❌ 查询失败: {e}")
    except Exception as e:
        print(f"❌ 程序执行出错: {e}")
    finally:
        try:
            cursor.close()
            conn.close()
            print("🔌 数据库连接已关闭")
        except:
            pass

if __name__ == "__main__":
    main()