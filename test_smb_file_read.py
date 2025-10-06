# test_smb_file_read.py
import os
from PIL import Image
from io import BytesIO
from modules.file_accessor import get_file_accessor
from modules.config import USE_SMB

def test_image_read(image_path):
    """测试读取SMB图片文件"""
    print(f"测试读取图片: {image_path}")
    
    accessor = get_file_accessor(USE_SMB)
    
    # 检查文件是否存在
    if not accessor.exists(image_path):
        print(f"❌ 文件不存在: {image_path}")
        return False
    
    print(f"✅ 文件存在: {image_path}")
    print(f"is_file: {accessor.is_file(image_path)}")
    
    try:
        # 尝试读取文件内容
        print("尝试打开文件...")
        with accessor.open(image_path, "rb") as f:
            print("文件打开成功")
            # 读取前几个字节检查文件头
            header = f.read(10)
            print(f"文件头: {header}")
            f.seek(0)  # 重置到文件开头
            
            # 读取整个文件
            file_content = f.read()
            print(f"文件大小: {len(file_content)} 字节")
            
            if len(file_content) == 0:
                print("❌ 文件为空")
                return False
        
        # 尝试用PIL打开图片
        print("尝试用PIL打开图片...")
        image = Image.open(BytesIO(file_content))
        print(f"✅ 图片打开成功: {image.format}, {image.size}, {image.mode}")
        
        # 显示图片信息
        print(f"格式: {image.format}")
        print(f"尺寸: {image.size}")
        print(f"模式: {image.mode}")
        
        return True
        
    except Exception as e:
        print(f"❌ 读取失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_file_types():
    """测试不同类型的文件读取"""
    accessor = get_file_accessor(USE_SMB)
    
    # 示例路径 - 请根据实际情况修改
    smb_base_path = r"\\192.168.1.2\Download"  # 修改为你的SMB路径
    
    print(f"扫描路径: {smb_base_path}")
    
    # 查找图片文件进行测试
    image_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff']
    
    for root, dirs, files in accessor.walk(smb_base_path):
        for file in files:
            file_lower = file.lower()
            if any(file_lower.endswith(ext) for ext in image_extensions):
                file_path = os.path.join(root, file).replace('/', '\\')
                print(f"\n--- 测试文件: {file_path} ---")
                
                # 限制测试数量
                success = test_image_read(file_path)
                if success:
                    print("✅ 测试成功")
                    return  # 只测试一个文件
                else:
                    print("❌ 测试失败，继续下一个")
        
        # 限制搜索深度
        if root.replace(smb_base_path, '').count('\\') >= 2:
            break

def test_text_file(text_path):
    """测试读取文本文件"""
    print(f"测试读取文本文件: {text_path}")
    
    accessor = get_file_accessor(USE_SMB)
    
    if not accessor.exists(text_path):
        print(f"❌ 文件不存在: {text_path}")
        return False
    
    try:
        print("尝试打开文本文件...")
        with accessor.open(text_path, "r", encoding='utf-8') as f:
            content = f.read(100)  # 只读前100字符
            print(f"✅ 读取成功，前100字符: {repr(content)}")
            return True
    except Exception as e:
        print(f"❌ 文本文件读取失败: {e}")
        return False

if __name__ == "__main__":
    # 测试图片文件读取
    test_file_types()
    
    # 如果有具体的文件路径，也可以直接测试
    # test_image_read(r"\\192.168.1.2\path\to\your\image.jpg")