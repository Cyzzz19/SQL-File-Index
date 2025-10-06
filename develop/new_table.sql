-- 删除旧表（如果存在）
DROP TABLE IF EXISTS file_metadata;

-- 创建新表（修复索引长度问题）
CREATE TABLE file_metadata (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    name_hash CHAR(64) NOT NULL,          -- 文件名的 SHA256（用于去重）
    path_prefix VARCHAR(200),              -- 路径前缀（标准化后，用于索引）
    full_path_hash CHAR(64) NOT NULL,      -- 完整路径的 SHA256（唯一索引）
    
    name TEXT NOT NULL,                    -- 完整文件名（支持超长）
    normalized_path TEXT,                  -- 标准化路径（不建索引，避免长度限制）
    parent_id BIGINT NULL,
    is_directory BOOLEAN NOT NULL DEFAULT FALSE,
    
    -- 基础元数据
    size BIGINT,
    created_at DATETIME,
    modified_at DATETIME,
    accessed_at DATETIME,
    mime_type VARCHAR(100),
    extension VARCHAR(100),
    permissions VARCHAR(20),
    owner VARCHAR(100),
    inode BIGINT,
    device_id BIGINT,
    
    -- 内容指纹
    content_hash CHAR(64),                 -- 文件内容 SHA256
    
    -- 智能预览
    text_preview TEXT,
    thumbnail LONGBLOB,
    waveform LONGBLOB,
    
    -- 索引优化（修复长度限制）
    UNIQUE KEY uk_path_hash (full_path_hash),      -- 64 字节，安全
    INDEX idx_name_hash (name_hash),               -- 64 字节，安全
    INDEX idx_prefix (path_prefix(191)),           -- VARCHAR(200) 的前 191 字符索引
    INDEX idx_mime (mime_type),                    -- 100 字节，安全
    INDEX idx_size (size),                         -- 数值，安全
    INDEX idx_parent (parent_id)                   -- 数值，安全
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 ROW_FORMAT=DYNAMIC;