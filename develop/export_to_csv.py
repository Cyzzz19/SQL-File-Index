import csv
import mysql.connector

# === 配置 ===
DB_CONFIG = {
    'user': 'root',
    'password': '123456',  # ←←← 改成你的 MySQL 密码
    'host': 'localhost',
    'database': 'smart_file_index',
    'charset': 'utf8mb4'  # 确保支持中文
}

OUTPUT_CSV = 'file_metadata_export.csv'  # ← 输出文件路径（可带中文）

# === 查询并导出 ===
conn = mysql.connector.connect(**DB_CONFIG)
cursor = conn.cursor(dictionary=True)  # 返回字典，方便取字段

cursor.execute("""
    SELECT 
        path,
        name,
        parent_path,
        is_directory,
        size,
        created_at,
        modified_at,
        permissions,
        owner,
        mime_type
    FROM file_metadata
    ORDER BY path
""")

# 写入 CSV
with open(OUTPUT_CSV, 'w', newline='', encoding='utf-8-sig') as f:
    # utf-8-sig 支持 Excel 正确显示中文（带 BOM）
    if cursor.column_names:
        writer = csv.DictWriter(f, fieldnames=cursor.column_names)
        writer.writeheader()
        for row in cursor:
            writer.writerow(row)

cursor.close()
conn.close()

print(f"✅ 成功导出 CSV 文件: {OUTPUT_CSV}")