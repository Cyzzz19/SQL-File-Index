# config.py
import os

# 数据库配置
DB_CONFIG = {
    'user': 'root',
    'password': '123456',  # ← 修改为你的 MySQL 密码
    'host': 'localhost',
    'database': 'smart_file_index',
    'charset': 'utf8mb4'
}
# SMB 服务器配置
SMB_CONFIG = {
    'server': '192.168.1.2',
    'share': r'\test',
    'username': 'admin',
    'password': '123456',
    'port': 445,
    'timeout': 30,  # 连接超时时间（秒）
    'max_retries': 3,  # 最大重试次数
    'buffer_size': 8192,  # 缓冲区大小
}

# 应用配置
ROOT_DIR = r"test\test2"
# SMB 路径根目录
SMB_ROOT_PATH = f"\\\\{SMB_CONFIG['server']}\\{SMB_CONFIG['share']}"
USE_SMB = True
if USE_SMB:
    ROOT_DIR = SMB_ROOT_PATH
else:
    pass


MAX_WORKERS = 1
SMB_MAX_WORKERS = 1
MAX_SIZE = 100 * 1024 * 1024  # 100MB
# 系统路径过滤列表
SYSTEM_DIRS = [
    '$RECYCLE.BIN', 'System Volume Information', 'hiberfil.sys',
    'pagefile.sys', 'swapfile.sys', '.', '..',
    '$WINDOWS.~BT', '$WINDOWS.~LS', '$WINDOWS.~WS', '$WINDOWS.~BT', '$WINDOWS.~LS', '$WINDOWS.~WS',
    '$WINDOWS.~TMP'
]

# 缩略图配置
THUMBNAIL_SIZE = 128
TEXT_PREVIEW_LENGTH = 200