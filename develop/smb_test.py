from smbclient import scandir, open_file

# 配置 SMB 服务器信息
server = "192.168.1.2"
share = "My_backup"
username = "admin"
password = "123456"
from smbclient import scandir, stat
import os

def smb_walk(top, username=None, password=None, port=445):
    """
    模拟 os.walk，递归遍历 SMB 目录。
    
    参数:
        top: SMB 路径，如 r"\\server\share\folder"
        username: 用户名
        password: 密码
        port: SMB 端口（默认 445）
    
    返回:
        生成器，每次 yield (dirpath, dirnames, filenames)
    """
    try:
        entries = scandir(top, username=username, password=password, port=port)
    except Exception as e:
        print(f"无法访问 {top}: {e}")
        return

    dirs = []
    files = []

    for entry in entries:
        if entry.is_dir():
            # 跳过 '.' 和 '..'
            if entry.name not in ('.', '..'):
                dirs.append(entry.name)
        else:
            files.append(entry.name)

    yield top, dirs, files

    # 递归遍历子目录
    for dirname in dirs:
        new_path = os.path.join(top, dirname)
        yield from smb_walk(new_path, username, password, port)


root_path = f"\\\\{server}\\{share}"

for dirpath, dirnames, filenames in smb_walk(root_path, username=username, password=password):
    print(f"目录: {dirpath}")
    print(f"  子目录: {dirnames}")
    print(f"  文件: {filenames}")
    print("-" * 50)