import os
import time
import mimetypes
import hashlib
import io
import mysql.connector
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
from tqdm import tqdm
from collections import defaultdict

# 可选依赖
try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PIL = True
except ImportError:
    HAS_PIL = False
    print("⚠️ 未安装 Pillow，缩略图功能受限")

try:
    import cv2
    import numpy as np
    HAS_OPENCV = True
except ImportError:
    HAS_OPENCV = False
    print("⚠️ 未安装 OpenCV，视频缩略图功能受限")

try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from scipy.io import wavfile
    HAS_AUDIO = True
except ImportError:
    HAS_AUDIO = False
    print("⚠️ 未安装 matplotlib/scipy，音频波形功能受限")

# PyTorch CUDA 支持
HAS_PYTORCH = False
try:
    import torch
    import torchvision.transforms as transforms
    from torch.nn import functional as F
    if torch.cuda.is_available():
        HAS_PYTORCH = True
        print(f"✅ PyTorch CUDA 支持已启用 (GPU: {torch.cuda.get_device_name()})")
    else:
        print("⚠️ PyTorch 安装但 CUDA 不可用")
except ImportError:
    print("⚠️ 未安装 PyTorch，CUDA 加速不可用")

# 配置
DB_CONFIG = {
    'user': 'root',
    'password': '123456',  # ← 修改为你的 MySQL 密码
    'host': 'localhost',
    'database': 'smart_file_index',
    'charset': 'utf8mb4'
}

ROOT_DIR = r".\score"  # ← 修改为你的目录
MAX_WORKERS = 30

# 尝试加载字体
try:
    font = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 14)
except:
    try:
        font = ImageFont.load_default()
    except:
        font = None

# 线程安全的数据库连接池
import queue
connection_pool = queue.Queue()

def create_connection():
    return mysql.connector.connect(**DB_CONFIG)

def get_connection():
    try:
        return connection_pool.get_nowait()
    except queue.Empty:
        return create_connection()

def put_connection(conn):
    conn.commit()  # 重要：提交事务！
    connection_pool.put(conn)

def normalize_path(path):
    """统一路径格式（Windows 路径标准化）"""
    return os.path.normpath(path).replace('\\', '/')

def is_system_path(path):
    """判断是否为系统路径（跳过）"""
    system_dirs = [
        '$RECYCLE.BIN', 'System Volume Information', 'hiberfil.sys',
        'pagefile.sys', 'swapfile.sys', 'Windows', 'Program Files', 'Program Files (x86)',
        '$WINDOWS.~BT', '$WINDOWS.~LS', '$WINDOWS.~WS', '$WINDOWS.~BT', '$WINDOWS.~LS', '$WINDOWS.~WS',
        '$WINDOWS.~TMP'
    ]
    path_parts = path.lower().split('/')
    for part in path_parts:
        if part in [d.lower() for d in system_dirs]:
            return True
    return False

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
        if font:
            draw.text((10, 50), ext.upper(), fill=(255, 255, 255), font=font)
        else:
            draw.text((10, 50), ext.upper(), fill=(255, 255, 255))
    except:
        draw.text((10, 50), ext.upper(), fill=(255, 255, 255))
    
    buf = io.BytesIO()
    img.save(buf, 'JPEG', quality=85)
    return buf.getvalue()

def process_image_pytorch(img):
    """使用 PyTorch CUDA 加速图像处理，保持长宽比"""
    if not HAS_PYTORCH:
        return img.resize((128, 128))
    
    try:
        width, height = img.size
        target_size = 128
        scale = min(target_size / width, target_size / height)
        new_width = int(width * scale)
        new_height = int(height * scale)
        
        transform = transforms.Compose([transforms.ToTensor()])
        img_tensor = transform(img).unsqueeze(0)
        img_tensor = img_tensor.cuda()
        resized_tensor = F.interpolate(img_tensor, size=(new_height, new_width), 
                                     mode='bilinear', align_corners=False)
        resized_tensor = resized_tensor.squeeze(0).cpu()
        resized_img = transforms.ToPILImage()(resized_tensor)
        
        if new_width == target_size and new_height == target_size:
            return resized_img
        background = Image.new('RGB', (target_size, target_size), (255, 255, 255))
        offset = ((target_size - new_width) // 2, (target_size - new_height) // 2)
        background.paste(resized_img, offset)
        return background
    except Exception as e:
        print(f"  ⚠️ PyTorch 图像处理失败: {e}")
        return img.resize((128, 128))

def process_video_frame_pytorch(frame, new_size):
    """使用 PyTorch 处理视频帧（支持自定义尺寸，修复参数和维度问题）"""
    # 检查PyTorch和CUDA是否可用
    if not HAS_PYTORCH or not torch.cuda.is_available():
        return cv2.resize(frame, new_size)  # 回退到OpenCV处理
    
    try:
        # 确保输入是正确的numpy数组格式
        if not isinstance(frame, np.ndarray):
            raise TypeError("输入必须是numpy数组")
            
        # 检查帧是否有正确的通道数 (BGR格式，3通道)
        if len(frame.shape) != 3 or frame.shape[2] != 3:
            raise ValueError(f"无效的帧格式，期望(高度, 宽度, 3)，得到{frame.shape}")
        
        # 转换BGR为RGB（OpenCV默认BGR，而PyTorch通常使用RGB）
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # 转换为张量并调整维度 (HWC -> CHW)
        frame_tensor = torch.from_numpy(frame_rgb).permute(2, 0, 1).float()
        
        # 添加批次维度并转移到GPU
        frame_tensor = frame_tensor.unsqueeze(0).cuda()
        
        # 使用PyTorch的插值函数进行缩放
        resized_tensor = F.interpolate(
            frame_tensor, 
            size=new_size,  # 新尺寸 (高度, 宽度)
            mode='bilinear', 
            align_corners=False
        )
        
        # 处理结果：移除批次维度，调整回HWC格式，并转移到CPU
        result = resized_tensor.squeeze(0).permute(1, 2, 0).cpu().numpy()
        
        # 转换回uint8类型并恢复BGR格式
        result = result.astype(np.uint8)
        result = cv2.cvtColor(result, cv2.COLOR_RGB2BGR)
        
        return result
        
    except Exception as e:
        print(f"  ⚠️ PyTorch 视频处理失败: {e}")
        # 出错时回退到OpenCV处理
        return cv2.resize(frame, new_size)


def generate_thumbnail_blob(file_path, mime_type):
    """为任意文件生成缩略图（返回 JPEG bytes 或 None，容错性优化）"""
    try:
        # 1. 图片处理
        if mime_type.startswith('image/') and HAS_PIL:
            with Image.open(file_path) as img:
                img = img.convert("RGB")
                # 保持长宽比缩放至128x128
                width, height = img.size
                target_size = 128
                scale = min(target_size / width, target_size / height)
                new_size = (int(width * scale), int(height * scale))
                img = img.resize(new_size, Image.Resampling.LANCZOS)
                # 居中放置到白色背景
                background = Image.new('RGB', (target_size, target_size), (255, 255, 255))
                offset = ((target_size - new_size[0]) // 2, (target_size - new_size[1]) // 2)
                background.paste(img, offset)
                # 转为bytes
                buf = io.BytesIO()
                background.save(buf, 'JPEG', quality=85)
                return buf.getvalue()
        
        # 2. 视频处理（修复process_video_frame_pytorch的参数错误）
        if mime_type.startswith('video/') and HAS_OPENCV:
            cap = cv2.VideoCapture(file_path)
            if not cap.isOpened():
                cap.release()
                raise Exception("无法打开视频文件")
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            if frame_count == 0:
                cap.release()
                raise Exception("视频无帧数据")
            # 取10%位置的帧（避免首帧黑屏）
            cap.set(cv2.CAP_PROP_POS_FRAMES, min(int(frame_count * 0.1), frame_count - 1))
            ret, frame = cap.read()
            cap.release()
            if not ret:
                raise Exception("无法读取视频帧")
            
            # 保持长宽比缩放
            height, width = frame.shape[:2]
            target_size = 128
            scale = min(target_size / width, target_size / height)
            new_size = (int(width * scale), int(height * scale))
            
            # PyTorch加速或OpenCV缩放
            if HAS_PYTORCH and torch.cuda.is_available():
                # 修复原函数的参数错误：传入正确的new_size
                frame = process_video_frame_pytorch(frame, new_size)
            else:
                frame = cv2.resize(frame, new_size)
            
            # 居中放置到白色背景
            background = np.ones((target_size, target_size, 3), dtype=np.uint8) * 255
            y_offset = (target_size - new_size[1]) // 2
            x_offset = (target_size - new_size[0]) // 2
            background[y_offset:y_offset+new_size[1], x_offset:x_offset+new_size[0]] = frame
            # 转为PIL图片并保存
            img = Image.fromarray(cv2.cvtColor(background, cv2.COLOR_BGR2RGB))  # 转换颜色通道
            buf = io.BytesIO()
            img.save(buf, 'JPEG', quality=85)
            return buf.getvalue()
        
        # 3. 音频/文本/通用图标处理（沿用原逻辑，增强异常捕获）
        if mime_type.startswith('audio/') and HAS_AUDIO:
            try:
                sample_rate, data = wavfile.read(file_path)
                if len(data.shape) > 1:
                    data = data.mean(axis=1)
                step = max(1, len(data) // 500)
                data = data[::step]
                # 生成波形图
                plt.figure(figsize=(1.28, 1.28), dpi=100)
                plt.axis('off')
                plt.plot(data, color='steelblue', linewidth=0.8)
                buf = io.BytesIO()
                plt.savefig(buf, format='png', bbox_inches='tight', pad_inches=0)
                plt.close()
                buf.seek(0)
                img = Image.open(buf).convert("RGB")
                img_buf = io.BytesIO()
                img.save(img_buf, 'JPEG', quality=85)
                return img_buf.getvalue()
            except Exception:
                pass
        
        if mime_type.startswith('text/') or mime_type in [
            'application/json', 'application/xml', 'application/javascript', 'application/x-python-code'
        ]:
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    lines = [f.readline().rstrip('\n')[:20] for _ in range(5)]  # 每行限制20字符
                text = '\n'.join(lines)
                img = Image.new('RGB', (128, 128), (240, 240, 240))
                draw = ImageDraw.Draw(img)
                y = 5
                for line in lines:
                    draw.text((5, y), line, fill=(0, 0, 0), font=font if font else None)
                    y += 20
                buf = io.BytesIO()
                img.save(buf, 'JPEG', quality=85)
                return buf.getvalue()
            except Exception:
                pass
        
        # 通用图标
        _, ext = os.path.splitext(file_path)
        return generate_generic_icon(ext.lower())
    
    except Exception as e:
        print(f"⚠️  缩略图生成失败 {os.path.basename(file_path)}: {str(e)}")
        return None  # 即使失败也返回None，避免中断文件插入

def process_file_task(file_path, parent_id):
    """单个文件处理任务（多线程）"""
    try:
        name = os.path.basename(file_path)
        normalized_path = normalize_path(file_path)
        name_hash = hashlib.sha256(name.encode()).hexdigest()
        full_path_hash = hashlib.sha256(normalized_path.encode()).hexdigest()
        path_prefix = get_path_prefix(normalized_path)
        
        is_dir = os.path.isdir(file_path)
        stat = os.stat(file_path)
        mime_type, _ = mimetypes.guess_type(file_path)
        mime_type = mime_type or 'application/octet-stream'
        
        _, ext = os.path.splitext(file_path)
        ext = ext.lower()[:100] if ext else ''
        
        if is_dir:
            dir_sig = f"{normalized_path}:{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat.st_mtime))}".encode()
            content_hash = hashlib.sha256(dir_sig).hexdigest()
            text_preview = thumbnail_blob = None
        else:
            content_hash = compute_file_hash(file_path)
            
            text_preview = None
            text_types = ['text/', 'application/json', 'application/xml', 'application/javascript']
            if any(mime_type.startswith(t) for t in text_types):
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        text_preview = f.read(200)
                except:
                    pass
            
            thumbnail_blob = generate_thumbnail_blob(file_path, mime_type)

        # 数据库插入（使用 ON DUPLICATE KEY UPDATE）
        conn = get_connection()
        cursor = conn.cursor()
        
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
            name_hash, path_prefix, full_path_hash, name, normalized_path, parent_id, is_dir,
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
        
        # 获取插入的 ID
        inserted_id = cursor.lastrowid or cursor.execute(
            "SELECT id FROM file_metadata WHERE full_path_hash = %s", (full_path_hash,)
        ).fetchone()[0]
        
        cursor.close()
        put_connection(conn)
        
        return file_path, inserted_id, True
    except Exception as e:
        return file_path, None, f"错误: {e}"

def main():
    print(f"📁 扫描目录: {ROOT_DIR}")
    
    # 线程安全的路径-ID映射（需加锁确保多线程读写安全）
    path_to_id = {}
    path_lock = threading.Lock()  # 新增：解决多线程读写path_to_id的竞争问题
    
    # 分层收集任务：目录优先于同深度文件，确保父目录先处理
    level_dict = defaultdict(lambda: {'dirs': [], 'files': []})  # 按深度区分目录和文件
    
    for root, dirs, files in os.walk(ROOT_DIR):
        # 过滤系统路径
        if is_system_path(root):
            dirs[:] = []  # 跳过系统目录的子目录
            continue
        
        # 计算目录深度（根目录深度为0）
        root_normalized = normalize_path(root)
        root_relative = root_normalized.replace(normalize_path(ROOT_DIR), "").lstrip("/")
        depth = root_relative.count("/") if root_relative else 0
        
        # 添加当前目录到对应深度的目录列表
        level_dict[depth]['dirs'].append(root_normalized)
        
        # 添加当前目录下的文件到对应深度的文件列表（文件深度=目录深度+1）
        for f in files:
            file_path = os.path.join(root, f)
            file_normalized = normalize_path(file_path)
            if not is_system_path(file_normalized):
                level_dict[depth + 1]['files'].append(file_normalized)
    
    # 按深度排序（浅层先处理）
    sorted_depths = sorted(level_dict.keys())
    total_tasks = sum(len(level['dirs']) + len(level['files']) for level in level_dict.values())
    print(f"📊 总计处理: {total_tasks} 项（按深度分层，目录优先）")
    print(f"⚙️  线程数: {MAX_WORKERS}")
    if HAS_PYTORCH and torch.cuda.is_available():
        print(f"⚡ PyTorch CUDA 已启用 (GPU: {torch.cuda.get_device_name()})")
    
    # 多线程处理：同深度内先处理目录，再处理文件
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        for depth in sorted_depths:
            current_level = level_dict[depth]
            current_tasks = []
            
            # 1. 先提交当前深度的目录任务（父目录必须先于子文件/子目录存在）
            for dir_path in current_level['dirs']:
                parent_path = normalize_path(os.path.dirname(dir_path))
                # 根目录的父ID为None，其他目录从path_to_id获取
                with path_lock:
                    parent_id = path_to_id.get(parent_path) if parent_path != dir_path else None
                # 提交目录处理任务
                future = executor.submit(process_file_task, dir_path, parent_id)
                current_tasks.append((future, dir_path, "dir"))
            
            # 2. 再提交当前深度的文件任务（依赖父目录已存在）
            for file_path in current_level['files']:
                parent_path = normalize_path(os.path.dirname(file_path))
                with path_lock:
                    parent_id = path_to_id.get(parent_path)
                # 若父目录ID不存在，跳过（避免子文件先于父目录处理）
                if not parent_id and parent_path != normalize_path(ROOT_DIR):
                    print(f"⚠️  跳过文件 {os.path.basename(file_path)}: 父目录ID不存在")
                    continue
                future = executor.submit(process_file_task, file_path, parent_id)
                current_tasks.append((future, file_path, "file"))
            
            # 处理当前深度的任务结果，更新path_to_id映射
            with tqdm(total=len(current_tasks), desc=f"处理深度 {depth}", unit="项") as pbar:
                for future, path, type_ in current_tasks:
                    try:
                        file_path, inserted_id, result = future.result()
                        if result is True:
                            # 线程安全地更新path_to_id
                            with path_lock:
                                path_to_id[normalize_path(file_path)] = inserted_id
                            pbar.set_postfix({"当前": os.path.basename(file_path)[:20]})
                        else:
                            print(f"\n❌ {file_path}: {result}")
                    except Exception as e:
                        print(f"\n❌ 任务执行失败 {path}: {str(e)}")
                    pbar.update(1)

    print("\n✅ 扫描完成！")

if __name__ == "__main__":
    main()