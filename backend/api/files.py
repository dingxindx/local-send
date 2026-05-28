"""
文件管理API - RESTful接口
支持文件和文件夹上传、下载、删除
"""

from flask import Blueprint, request, jsonify, send_file, abort
from werkzeug.utils import secure_filename
from datetime import datetime
import os
import zipfile
import io
import shutil

files_bp = Blueprint("files", __name__)

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "../../LocalSend_Files")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def get_file_type(ext):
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

def format_size(size):
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024.0:
            return f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{size:.1f} PB"

def get_folder_size(folder_path):
    """计算文件夹大小"""
    total_size = 0
    for root, dirs, files in os.walk(folder_path):
        for filename in files:
            try:
                total_size += os.path.getsize(os.path.join(root, filename))
            except:
                pass
    return total_size

@files_bp.route("/list", methods=["GET"])
def list_files():
    """获取文件和文件夹列表（递归）"""
    items = []
    total_size = 0
    total_files = 0
    total_folders = 0

    try:
        for root, dirs, filenames in os.walk(UPLOAD_FOLDER):
            # 列出当前目录下的文件夹
            for dirname in dirs:
                dir_path = os.path.join(root, dirname)
                relative_path = os.path.relpath(dir_path, UPLOAD_FOLDER)
                size = get_folder_size(dir_path)
                total_size += size
                total_folders += 1
                
                items.append({
                    "id": relative_path,
                    "path": relative_path,
                    "name": dirname,
                    "size": size,
                    "size_formatted": format_size(size),
                    "is_directory": True,
                    "type": "directory",
                    "extension": "",
                    "created_at": datetime.fromtimestamp(os.path.getctime(dir_path)).isoformat(),
                    "modified_at": datetime.fromtimestamp(os.path.getmtime(dir_path)).isoformat()
                })
            
            # 列出当前目录下的文件
            for filename in filenames:
                filepath = os.path.join(root, filename)
                relative_path = os.path.relpath(filepath, UPLOAD_FOLDER)
                size = os.path.getsize(filepath)
                total_size += size
                total_files += 1
                
                ext = filename.split(".")[-1] if "." in filename else ""
                
                items.append({
                    "id": relative_path,
                    "path": relative_path,
                    "name": filename,
                    "size": size,
                    "size_formatted": format_size(size),
                    "is_directory": False,
                    "type": get_file_type(ext),
                    "extension": ext,
                    "created_at": datetime.fromtimestamp(os.path.getctime(filepath)).isoformat(),
                    "modified_at": datetime.fromtimestamp(os.path.getmtime(filepath)).isoformat()
                })

        # 按修改时间排序，最新的在前面
        items.sort(key=lambda x: x.get('modified_at', 0), reverse=True)

        return jsonify({
            "items": items,
            "total": len(items),
            "total_files": total_files,
            "total_folders": total_folders,
            "total_size": total_size,
            "total_size_formatted": format_size(total_size)
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@files_bp.route("/upload", methods=["POST"])
def upload_file():
    """上传文件（支持文件夹上传）"""
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "Empty filename"}), 400

    relative_path = request.form.get("relativePath", "")
    
    filename = secure_filename(file.filename)
    
    if relative_path:
        folder_part = os.path.dirname(relative_path)
        if folder_part:
            save_folder = os.path.join(UPLOAD_FOLDER, folder_part)
            os.makedirs(save_folder, exist_ok=True)
            filepath = os.path.join(save_folder, filename)
        else:
            filepath = os.path.join(UPLOAD_FOLDER, filename)
    else:
        filepath = os.path.join(UPLOAD_FOLDER, filename)

    try:
        file.save(filepath)

        return jsonify({
            "success": True,
            "file": {
                "name": filename,
                "size": format_size(os.path.getsize(filepath))
            }
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@files_bp.route("/download/<path:file_path>", methods=["GET"])
def download_file(file_path):
    """下载单个文件"""
    try:
        filepath = os.path.join(UPLOAD_FOLDER, file_path)

        if not os.path.exists(filepath):
            return jsonify({"error": "File not found"}), 404

        if os.path.isdir(filepath):
            return jsonify({"error": "Use /download-folder for directories"}), 400

        return send_file(
            filepath,
            as_attachment=True,
            download_name=os.path.basename(filepath)
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@files_bp.route("/download-folder/<path:folder_path>", methods=["GET"])
def download_folder(folder_path):
    """下载文件夹（打包为ZIP）"""
    try:
        folderpath = os.path.join(UPLOAD_FOLDER, folder_path)

        if not os.path.exists(folderpath):
            return jsonify({"error": "Folder not found"}), 404

        if not os.path.isdir(folderpath):
            return jsonify({"error": "Path is not a directory"}), 400

        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            for root, dirs, files in os.walk(folderpath):
                for filename in files:
                    file_path = os.path.join(root, filename)
                    arcname = os.path.relpath(file_path, UPLOAD_FOLDER)
                    zip_file.write(file_path, arcname)

        zip_buffer.seek(0)
        folder_name = os.path.basename(folderpath)
        return send_file(
            zip_buffer,
            as_attachment=True,
            download_name=folder_name + '.zip',
            mimetype='application/zip'
        )

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@files_bp.route("/delete", methods=["POST"])
def delete_item():
    """删除文件或文件夹"""
    try:
        data = request.get_json()
        path = data.get("path", "")
        is_directory = data.get("is_directory", False)

        if not path:
            return jsonify({"error": "Missing path"}), 400

        full_path = os.path.join(UPLOAD_FOLDER, path)

        if not os.path.exists(full_path):
            return jsonify({"error": "Item not found"}), 404

        if is_directory:
            shutil.rmtree(full_path)
        else:
            os.remove(full_path)

        return jsonify({"success": True, "message": "Deleted successfully"})

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@files_bp.route("/preview/<path:file_path>", methods=["GET"])
def preview_file(file_path):
    """预览文件（图片等直接显示）"""
    try:
        filepath = os.path.join(UPLOAD_FOLDER, file_path)

        if not os.path.exists(filepath):
            return jsonify({"error": "File not found"}), 404

        if os.path.isdir(filepath):
            return jsonify({"error": "Cannot preview directories"}), 400

        filename = os.path.basename(filepath)
        ext = filename.split(".")[-1].lower() if "." in filename else ""
        
        if ext in ['jpg', 'jpeg', 'png', 'gif', 'webp', 'svg', 'bmp']:
            return send_file(filepath)

        return send_file(filepath, as_attachment=True)

    except Exception as e:
        return jsonify({"error": str(e)}), 500
