# thumbnail_generator.py
import io
import os
from PIL import Image, ImageDraw, ImageFont
import cv2
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.io import wavfile
import torch
import torchvision.transforms as transforms
from torch.nn import functional as F
from .file_accessor import get_file_accessor
from .config import USE_SMB
class ThumbnailGenerator:
    def __init__(self):
        # 尝试加载字体
        try:
            self.font = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 14)
        except:
            try:
                self.font = ImageFont.load_default()
            except:
                self.font = None
        
        # 颜色映射
        self.color_map = {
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
    
    def generate_generic_icon(self, ext):
        """生成带扩展名的通用图标"""
        bg_color = self.color_map.get(ext, (150, 150, 150))
        
        img = Image.new('RGB', (128, 128), color=bg_color)
        draw = ImageDraw.Draw(img)
        
        try:
            if self.font:
                draw.text((10, 50), ext.upper(), fill=(255, 255, 255), font=self.font)
            else:
                draw.text((10, 50), ext.upper(), fill=(255, 255, 255))
        except:
            draw.text((10, 50), ext.upper(), fill=(255, 255, 255))
        
        buf = io.BytesIO()
        img.save(buf, 'JPEG', quality=85)
        return buf.getvalue()
    
    def resize_with_aspect_ratio(self, img, target_size=128):
        """保持长宽比的图像缩放"""
        width, height = img.size
        scale = min(target_size / width, target_size / height)
        new_width = int(width * scale)
        new_height = int(height * scale)
        
        img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # 创建目标尺寸的背景图像
        if new_width == target_size and new_height == target_size:
            return img
        
        background = Image.new('RGB', (target_size, target_size), (255, 255, 255))
        offset = ((target_size - new_width) // 2, (target_size - new_height) // 2)
        background.paste(img, offset)
        return background
    
    def process_image_pytorch(self, img):
        """使用 PyTorch CUDA 加速图像处理"""
        if not torch.cuda.is_available():
            return self.resize_with_aspect_ratio(img)
        
        try:
            width, height = img.size
            target_size = 128
            scale = min(target_size / width, target_size / height)
            new_width = int(width * scale)
            new_height = int(height * scale)
            
            transform = transforms.Compose([
                transforms.ToTensor(),
            ])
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
            return self.resize_with_aspect_ratio(img)
    
    def generate_thumbnail_blob(self, file_path, mime_type):
        """为任意文件生成缩略图（返回 JPEG bytes 或 None）"""
        try:
            # 获取文件访问器
            file_accessor = get_file_accessor(USE_SMB) if USE_SMB else None
            
            if mime_type.startswith('image/'):
                return self._generate_image_thumbnail(file_path, file_accessor)
            elif mime_type.startswith('video/'):
                return self._generate_video_thumbnail(file_path, file_accessor)
            elif mime_type.startswith('audio/'):
                return self._generate_audio_thumbnail(file_path, file_accessor)
            elif self._is_text_type(mime_type):
                return self._generate_text_thumbnail(file_path, file_accessor)
            else:
                _, ext = os.path.splitext(file_path)
                return self.generate_generic_icon(ext.lower())
        except Exception as e:
            return None
    
    def _generate_image_thumbnail(self, file_path, file_accessor=None):
        """生成图片缩略图"""
        try:
            if file_accessor:
                # 使用文件访问器打开文件
                with file_accessor.open(file_path, 'rb') as f:
                    img = Image.open(io.BytesIO(f.read()))
            else:
                # 本地文件访问
                img = Image.open(file_path)
            
            if torch.cuda.is_available():
                img = self.process_image_pytorch(img)
            else:
                img = self.resize_with_aspect_ratio(img)
            
            img = img.convert("RGB")
            buf = io.BytesIO()
            img.save(buf, 'JPEG', quality=85)
            return buf.getvalue()
        except Exception as e:
            print(f"生成图片缩略图失败 {file_path}: {e}")
            return None
    
    def _generate_video_thumbnail(self, file_path, file_accessor=None):
        """生成视频缩略图"""
        try:
            if file_accessor:
                # 对于SMB，我们不能直接用OpenCV访问，需要先下载到本地临时文件
                import tempfile
                with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as temp_file:
                    with file_accessor.open(file_path, 'rb') as f:
                        temp_file.write(f.read())
                    temp_path = temp_file.name
                
                cap = cv2.VideoCapture(temp_path)
                # 生成缩略图的代码...
                frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                result = None
                if frame_count > 0:
                    pos = int(frame_count * 0.1)
                    cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
                    ret, frame = cap.read()
                    cap.release()
                    if ret:
                        height, width = frame.shape[:2]
                        target_size = 128
                        scale = min(target_size / width, target_size / height)
                        new_width = int(width * scale)
                        new_height = int(height * scale)
                        
                        frame = cv2.resize(frame, (new_width, new_height))
                        
                        if new_width == target_size and new_height == target_size:
                            pass
                        else:
                            background = np.ones((target_size, target_size, 3), dtype=np.uint8) * 255
                            y_offset = (target_size - new_height) // 2
                            x_offset = (target_size - new_width) // 2
                            background[y_offset:y_offset+new_height, x_offset:x_offset+new_width] = frame
                            frame = background
                        
                        img = Image.fromarray(frame)
                        buf = io.BytesIO()
                        img.save(buf, 'JPEG', quality=85)
                        result = buf.getvalue()
                
                # 删除临时文件
                import os
                os.unlink(temp_path)
                return result
            else:
                # 本地文件访问
                cap = cv2.VideoCapture(file_path)
                frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                if frame_count > 0:
                    pos = int(frame_count * 0.1)
                    cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
                    ret, frame = cap.read()
                    cap.release()
                    if ret:
                        height, width = frame.shape[:2]
                        target_size = 128
                        scale = min(target_size / width, target_size / height)
                        new_width = int(width * scale)
                        new_height = int(height * scale)
                        
                        frame = cv2.resize(frame, (new_width, new_height))
                        
                        if new_width == target_size and new_height == target_size:
                            pass
                        else:
                            background = np.ones((target_size, target_size, 3), dtype=np.uint8) * 255
                            y_offset = (target_size - new_height) // 2
                            x_offset = (target_size - new_width) // 2
                            background[y_offset:y_offset+new_height, x_offset:x_offset+new_width] = frame
                            frame = background
                        
                        img = Image.fromarray(frame)
                        buf = io.BytesIO()
                        img.save(buf, 'JPEG', quality=85)
                        return buf.getvalue()
                return None
        except Exception as e:
            print(f"生成视频缩略图失败 {file_path}: {e}")
            return None
    
    def _generate_audio_thumbnail(self, file_path, file_accessor=None):
        """生成音频波形缩略图"""
        try:
            if file_accessor:
                # 对于SMB，需要先下载到本地临时文件
                import tempfile
                with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as temp_file:
                    with file_accessor.open(file_path, 'rb') as f:
                        temp_file.write(f.read())
                    temp_path = temp_file.name
                
                # 检查是否是WAV文件
                if temp_path.lower().endswith('.wav'):
                    sample_rate, data = wavfile.read(temp_path)
                    if len(data.shape) > 1:
                        data = data.mean(axis=1)
                else:
                    # 对于MP3等其他音频格式，使用librosa或pydub
                    try:
                        import librosa
                        data, sample_rate = librosa.load(temp_path, sr=None)
                    except ImportError:
                        try:
                            import pydub
                            audio = pydub.AudioSegment.from_file(temp_path)
                            data = np.array(audio.get_array_of_samples())
                            sample_rate = audio.frame_rate
                            if audio.channels > 1:
                                data = data.reshape((-1, audio.channels)).mean(axis=1)
                        except ImportError:
                            print(f"需要安装 librosa 或 pydub 来处理非WAV音频文件: {file_path}")
                            # 删除临时文件
                            import os
                            os.unlink(temp_path)
                            return None
                
                step = max(1, len(data) // 500)
                data = data[::step]
                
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
                result = img_buf.getvalue()
                
                # 删除临时文件
                import os
                os.unlink(temp_path)
                return result
            else:
                # 本地文件访问
                if file_path.lower().endswith('.wav'):
                    sample_rate, data = wavfile.read(file_path)
                    if len(data.shape) > 1:
                        data = data.mean(axis=1)
                else:
                    # 对于MP3等其他音频格式
                    try:
                        import librosa
                        data, sample_rate = librosa.load(file_path, sr=None)
                    except ImportError:
                        try:
                            import pydub
                            audio = pydub.AudioSegment.from_file(file_path)
                            data = np.array(audio.get_array_of_samples())
                            sample_rate = audio.frame_rate
                            if audio.channels > 1:
                                data = data.reshape((-1, audio.channels)).mean(axis=1)
                        except ImportError:
                            print(f"需要安装 librosa 或 pydub 来处理非WAV音频文件: {file_path}")
                            return None
                
                step = max(1, len(data) // 500)
                data = data[::step]
                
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
        except Exception as e:
            print(f"生成音频缩略图失败 {file_path}: {e}")
            return None
    def _generate_text_thumbnail(self, file_path, file_accessor=None):
        """生成文本预览缩略图"""
        try:
            if file_accessor:
                # 使用文件访问器读取文本
                lines = []
                with file_accessor.open(file_path, 'r', encoding='utf-8') as f:
                    for _ in range(5):
                        line = f.readline().rstrip('\n')
                        if not line:
                            break
                        lines.append(line)
            else:
                # 本地文件访问
                with open(file_path, 'r', encoding='utf-8') as f:
                    lines = [f.readline().rstrip('\n') for _ in range(5)]
            
            text = '\n'.join(lines)
            
            img = Image.new('RGB', (128, 128), color=(240, 240, 240))
            draw = ImageDraw.Draw(img)
            y = 5
            for line in lines:
                draw.text((5, y), line[:20], fill=(0, 0, 0), font=self.font)
                y += 20
                if y > 120:
                    break
            buf = io.BytesIO()
            img.save(buf, 'JPEG', quality=85)
            return buf.getvalue()
        except Exception as e:
            print(f"生成文本缩略图失败 {file_path}: {e}")
            return None
    
    def _is_text_type(self, mime_type):
        """判断是否为文本类型"""
        text_types = ['text/', 'application/json', 'application/xml', 'application/javascript']
        return any(mime_type.startswith(t) for t in text_types)
    
# 全局缩略图生成器实例
thumbnail_generator = ThumbnailGenerator()