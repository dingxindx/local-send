#!/usr/bin/env python3
"""
存储服务 - 管理文件索引
支持真实文件存储和索引模式（不拷贝文件）
"""

import os
import json
import uuid
from datetime import datetime
from pathlib import Path

INDEX_FILE = "file_index.json"
UPLOAD_FOLDER = "shared_files"

class FileStorage:
    def __init__(self, upload_folder=None):
        self.upload_folder = upload_folder or UPLOAD_FOLDER
        self.index_path = os.path.join(self.upload_folder, INDEX_FILE)
        os.makedirs(self.upload_folder, exist_ok=True)
        self._load_index()

    def _load_index(self):
        """加载索引文件"""
        if os.path.exists(self.index_path):
            try:
                with open(self.index_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.indexes = data.get('indexes', [])
            except:
                self.indexes = []
        else:
            self.indexes = []

    def _save_index(self):
        """保存索引文件"""
        data = {
            'version': '1.0',
            'indexes': self.indexes
        }
        with open(self.index_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def _get_file_type(self, ext):
        """获取文件类型分类"""
        ext = ext.lower()
        types = {
            'image': ['jpg', 'jpeg', 'png', 'gif', 'webp', 'svg', 'bmp', 'ico'],
            'video': ['mp4', 'mov', 'avi', 'mkv', 'webm', 'flv'],
            'audio': ['mp3', 'wav', 'flac', 'aac', 'ogg', 'm4a'],
            'archive': ['zip', 'rar', '7z', 'tar', 'gz', 'bz2'],
            'document': ['doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'pdf', 'txt', 'md'],
            'code': ['py', 'js', 'html', 'css', 'json', 'xml', 'yaml', 'yml', 'sql'],
            'app': ['apk', 'ipa', 'exe', 'dmg', 'pkg', 'deb', 'rpm']
        }
        for t, exts in types.items():
            if ext in exts:
                return t
        return "unknown"

    def _format_size(self, size):
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} PB"

    def add_index(self, original_path, name=None):
        """添加本地文件索引（不拷贝文件）"""
        original_path = os.path.abspath(original_path)
        
        if not os.path.exists(original_path):
            return None, "文件或文件夹不存在"

        is_directory = os.path.isdir(original_path)
        basename = name or os.path.basename(original_path)
        
        if is_directory:
            # 文件夹 - 递归添加所有文件
            total_added = 0
            for root, dirs, files in os.walk(original_path):
                for filename in files:
                    filepath = os.path.join(root, filename)
                    rel_path = os.path.relpath(filepath, original_path)
                    file_id = str(uuid.uuid4())
                    size = os.path.getsize(filepath)
                    ext = filename.split(".")[-1] if "." in filename else ""
                    
                    self.indexes.append({
                        "id": file_id,
                        "name": os.path.join(basename, rel_path),
                        "original_path": filepath,
                        "size": size,
                        "size_formatted": self._format_size(size),
                        "type": self._get_file_type(ext),
                        "extension": ext,
                        "is_directory": False,
                        "is_indexed": True,
                        "created_at": datetime.fromtimestamp(os.path.getctime(filepath)).isoformat(),
                        "modified_at": datetime.fromtimestamp(os.path.getmtime(filepath)).isoformat()
                    })
                    total_added += 1
            self._save_index()
            return total_added, f"成功添加 {total_added} 个文件索引"
        else:
            # 单个文件
            file_id = str(uuid.uuid4())
            size = os.path.getsize(original_path)
            ext = basename.split(".")[-1] if "." in basename else ""
            
            self.indexes.append({
                "id": file_id,
                "name": basename,
                "original_path": original_path,
                "size": size,
                "size_formatted": self._format_size(size),
                "type": self._get_file_type(ext),
                "extension": ext,
                "is_directory": False,
                "is_indexed": True,
                "created_at": datetime.fromtimestamp(os.path.getctime(original_path)).isoformat(),
                "modified_at": datetime.fromtimestamp(os.path.getmtime(original_path)).isoformat()
            })
            self._save_index()
            return 1, "成功添加文件索引"

    def remove_index(self, file_id):
        """删除索引"""
        for i, item in enumerate(self.indexes):
            if item['id'] == file_id:
                del self.indexes[i]
                self._save_index()
                return True, "删除成功"
        return False, "索引不存在"

    def get_all_files(self):
        """获取所有文件（包括索引和真实文件）"""
        files = []
        
        # 先获取真实文件
        try:
            for filename in os.listdir(self.upload_folder):
                filepath = os.path.join(self.upload_folder, filename)
                if os.path.isfile(filepath) and filename != INDEX_FILE:
                    size = os.path.getsize(filepath)
                    ext = filename.split(".")[-1] if "." in filename else ""
                    files.append({
                        "id": filename,
                        "name": filename,
                        "path": filepath,
                        "size": size,
                        "size_formatted": self._format_size(size),
                        "type": self._get_file_type(ext),
                        "extension": ext,
                        "is_directory": False,
                        "is_indexed": False,
                        "created_at": datetime.fromtimestamp(os.path.getctime(filepath)).isoformat(),
                        "modified_at": datetime.fromtimestamp(os.path.getmtime(filepath)).isoformat()
                    })
        except Exception as e:
            pass
        
        # 添加索引文件
        for index in self.indexes:
            files.append(index)
        
        # 按修改时间排序
        files.sort(key=lambda x: x.get('modified_at', ''), reverse=True)
        return files

    def get_file_path(self, file_id):
        """获取文件真实路径"""
        # 先检查索引
        for index in self.indexes:
            if index['id'] == file_id:
                return index['original_path']
        
        # 检查真实文件
        filepath = os.path.join(self.upload_folder, file_id)
        if os.path.exists(filepath):
            return filepath
        
        return None

    def delete_file(self, file_id):
        """删除文件或索引"""
        # 先检查索引
        for i, index in enumerate(self.indexes):
            if index['id'] == file_id:
                del self.indexes[i]
                self._save_index()
                return True, "索引已删除"
        
        # 检查真实文件
        filepath = os.path.join(self.upload_folder, file_id)
        if os.path.exists(filepath):
            os.remove(filepath)
            return True, "文件已删除"
        
        return False, "文件或索引不存在"

    def list_indexes(self):
        """列出所有索引"""
        return self.indexes

    def clear_all_indexes(self):
        """清空所有索引"""
        self.indexes = []
        self._save_index()
        return len(self.indexes)
