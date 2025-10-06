# modules/database.py
import mysql.connector
import queue
import threading
from .config import DB_CONFIG

class DatabaseManager:
    def __init__(self):
        self.connection_pool = queue.Queue()
        self.lock = threading.Lock()
    
    def create_connection(self):
        return mysql.connector.connect(**DB_CONFIG)
    
    def get_connection(self):
        try:
            return self.connection_pool.get_nowait()
        except queue.Empty:
            return self.create_connection()
    
    def put_connection(self, conn):
        with self.lock:
            conn.commit()
            self.connection_pool.put(conn)
    
    def execute_query(self, query, params=None, fetch=False):
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(query, params)
            result = cursor.fetchall() if fetch else None
            self.put_connection(conn)
            return result
        except Exception as e:
            conn.rollback()
            self.put_connection(conn)
            raise e
        finally:
            cursor.close()
    
    def insert_or_update_file(self, file_data):
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # 先查询是否已存在
            cursor.execute(
                "SELECT id FROM file_metadata WHERE full_path_hash = %s", 
                (file_data['full_path_hash'],)
            )
            existing = cursor.fetchone()
            
            if existing:
                # 更新现有记录
                query = """
                UPDATE file_metadata SET
                    size = %s, modified_at = %s, accessed_at = %s,
                    text_preview = %s, thumbnail = %s, parent_id = %s
                WHERE full_path_hash = %s
                """
                cursor.execute(query, (
                    file_data['size'],
                    file_data['modified_at'],
                    file_data['accessed_at'],
                    file_data['text_preview'],
                    file_data['thumbnail'],
                    file_data['parent_id'],
                    file_data['full_path_hash']
                ))
                inserted_id = existing[0]
            else:
                # 插入新记录
                query = """
                INSERT INTO file_metadata 
                (name_hash, path_prefix, full_path_hash, name, normalized_path, parent_id, is_directory, 
                 size, created_at, modified_at, accessed_at, mime_type, extension,
                 permissions, owner, inode, device_id, content_hash, text_preview, thumbnail)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """
                cursor.execute(query, (
                    file_data['name_hash'], file_data['path_prefix'], file_data['full_path_hash'], 
                    file_data['name'], file_data['normalized_path'], file_data['parent_id'], 
                    file_data['is_directory'], file_data['size'], file_data['created_at'], 
                    file_data['modified_at'], file_data['accessed_at'], file_data['mime_type'], 
                    file_data['extension'], file_data['permissions'], file_data['owner'], 
                    file_data['inode'], file_data['device_id'], file_data['content_hash'], 
                    file_data['text_preview'], file_data['thumbnail']
                ))
                inserted_id = cursor.lastrowid
            
            self.put_connection(conn)
            return inserted_id
        except Exception as e:
            conn.rollback()
            self.put_connection(conn)
            raise e
        finally:
            cursor.close()

# 全局数据库管理器实例
db_manager = DatabaseManager()