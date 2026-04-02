import os
import ctypes
from datetime import datetime


def get_file_info(filepath):
    """
    获取文件的详细信息

    Returns:
        dict with keys: extension, file_type, company, product, description, version,
                       is_executable, is_system_file
    """
    info = {
        'extension': os.path.splitext(filepath)[1].lower(),
        'file_type': '未知',
        'company': '',
        'product': '',
        'description': '',
        'version': '',
        'is_executable': False,
        'is_system_file': False
    }

    # 判断是否是可执行文件或系统文件
    dangerous_exts = {'.exe', '.dll', '.sys', '.ocx', '.scr', '.msi', '.cab'}
    info['is_executable'] = info['extension'] in dangerous_exts

    # Windows系统文件检查
    system_paths = ['\\Windows\\', '\\Program Files', '\\Program Files (x86)',
                    '\\ProgramData\\', '\\System Volume Information']
    filepath_lower = filepath.lower()
    for sp in system_paths:
        if sp.lower() in filepath_lower:
            info['is_system_file'] = True
            break

    # 尝试使用Windows API获取文件版本信息
    try:
        version_info = _get_file_version_info_windows(filepath)
        if version_info:
            info.update(version_info)
    except:
        pass

    # 根据扩展名判断文件类型（当没有版本信息时）
    if not info['description']:
        info['file_type'] = _get_file_type_from_ext(info['extension'])

    return info


def _get_file_version_info_windows(filepath):
    """
    使用Windows API获取文件版本信息
    返回字典或None
    """
    try:
        from ctypes import wintypes, POINTER, byref, ctypes

        class LANGANDCODEPAGE(ctypes.Structure):
            _fields_ = [
                ('wLanguage', wintypes.WORD),
                ('wCodePage', wintypes.WORD),
            ]

        # 获取文件版本信息大小
        size = ctypes.windll.version.GetFileVersionInfoSizeW(filepath, None)
        if size <= 0:
            return None

        # 分配缓冲区
        buffer = ctypes.create_string_buffer(size)

        # 获取版本信息
        if not ctypes.windll.version.GetFileVersionInfoW(filepath, 0, size, buffer):
            return None

        # 获取翻译信息
        lpTranslate = POINTER(LANGANDCODEPAGE)
        lpcbTranslate = wintypes.DWORD()

        if not ctypes.windll.version.VerQueryValueW(buffer, '\\VarFileInfo\\Translation',
                                                      byref(lpTranslate), byref(lpcbTranslate)):
            return None

        if lpcbTranslate.value < ctypes.sizeof(LANGANDCODEPAGE):
            return None

        # 读取语言和代码页
        lang_codepage = lpTranslate[0]
        subblock = f'\\StringFileInfo\\{lang_codepage.wLanguage:04X}{lang_codepage.wCodePage:04X}\\'

        def get_string(name):
            lpBuffer = ctypes.c_wchar_p()
            cbBuffer = wintypes.DWORD()
            if ctypes.windll.version.VerQueryValueW(buffer, (subblock + name).encode('utf-16-le'),
                                                      byref(lpBuffer), byref(cbBuffer)):
                return lpBuffer.value
            return ''

        return {
            'company': get_string('CompanyName'),
            'product': get_string('ProductName'),
            'description': get_string('FileDescription'),
            'version': get_string('FileVersion'),
        }
    except:
        return None


def _get_file_type_from_ext(ext):
    """根据扩展名获取文件类型描述"""
    file_type_map = {
        '.jpg': '图片文件 (JPEG)',
        '.jpeg': '图片文件 (JPEG)',
        '.png': '图片文件 (PNG)',
        '.gif': '图片文件 (GIF)',
        '.bmp': '图片文件 (BMP)',
        '.ico': '图标文件',
        '.svg': '矢量图形',
        '.webp': '图片文件 (WebP)',
        '.mp4': '视频文件 (MP4)',
        '.avi': '视频文件 (AVI)',
        '.mkv': '视频文件 (MKV)',
        '.mov': '视频文件 (MOV)',
        '.wmv': '视频文件 (WMV)',
        '.flv': '视频文件 (FLV)',
        '.mp3': '音频文件 (MP3)',
        '.wav': '音频文件 (WAV)',
        '.flac': '音频文件 (FLAC)',
        '.aac': '音频文件 (AAC)',
        '.ogg': '音频文件 (OGG)',
        '.wma': '音频文件 (WMA)',
        '.pdf': 'PDF文档',
        '.doc': 'Word文档',
        '.docx': 'Word文档',
        '.xls': 'Excel表格',
        '.xlsx': 'Excel表格',
        '.ppt': 'PowerPoint演示',
        '.pptx': 'PowerPoint演示',
        '.txt': '文本文件',
        '.md': 'Markdown文档',
        '.csv': 'CSV数据文件',
        '.json': 'JSON数据文件',
        '.xml': 'XML数据文件',
        '.html': '网页文件',
        '.htm': '网页文件',
        '.css': '样式表文件',
        '.js': 'JavaScript代码',
        '.py': 'Python代码',
        '.java': 'Java代码',
        '.c': 'C代码',
        '.cpp': 'C++代码',
        '.h': '头文件',
        '.cs': 'C#代码',
        '.go': 'Go代码',
        '.rs': 'Rust代码',
        '.php': 'PHP代码',
        '.rb': 'Ruby代码',
        '.swift': 'Swift代码',
        '.kt': 'Kotlin代码',
        '.zip': '压缩文件 (ZIP)',
        '.rar': '压缩文件 (RAR)',
        '.7z': '压缩文件 (7Z)',
        '.tar': '压缩文件 (TAR)',
        '.gz': '压缩文件 (GZ)',
        '.bz2': '压缩文件 (BZ2)',
        '.iso': '磁盘镜像文件',
        '.img': '磁盘镜像文件',
        '.exe': '可执行程序',
        '.dll': '动态链接库',
        '.sys': '系统文件',
        '.msi': '安装程序',
        '.bat': '批处理脚本',
        '.cmd': '命令脚本',
        '.ps1': 'PowerShell脚本',
        '.sh': 'Shell脚本',
        '.log': '日志文件',
        '.tmp': '临时文件',
        '.bak': '备份文件',
        '.old': '旧文件',
        '.cache': '缓存文件',
        '.dat': '数据文件',
        '.db': '数据库文件',
        '.sqlite': 'SQLite数据库',
        '.mdb': 'Access数据库',
        '.psd': 'Photoshop文档',
        '.ai': 'Illustrator文档',
        '.cdr': 'CorelDRAW文档',
        '.skp': 'SketchUp模型',
        '.3ds': '3DS MAX模型',
        '.obj': '3D模型文件',
        '.blend': 'Blender模型',
        '.ttf': 'TrueType字体',
        '.otf': 'OpenType字体',
        '.woff': 'Web字体',
        '.woff2': 'Web字体',
    }
    return file_type_map.get(ext, f'文件 ({ext})' if ext else '无扩展名文件')


def scan_large_files(drive, min_size_mb=100, progress_callback=None):
    """
    扫描指定驱动器中的大文件

    Args:
        drive: 驱动器路径，如 'C:\\' 或 'D:\\'
        min_size_mb: 最小文件大小（MB），默认100MB
        progress_callback: 进度回调函数，用于报告扫描进度

    Returns:
        文件列表，按大小降序排列
        [(path, size_bytes, modified_time, accessed_time, score, score_reasons), ...]
        score: 0-100, 分数越高越建议保留
        score_reasons: [字符串列表]，说明评分原因
    """
    min_size_bytes = min_size_mb * 1024 * 1024
    results = []
    scanned_count = 0

    try:
        for root, dirs, files in os.walk(drive):
            # 跳过系统目录
            dirs[:] = [d for d in dirs if not d.startswith('.')
                      and d not in ('Windows', '$RECYCLE.BIN', 'System Volume Information')]

            for filename in files:
                filepath = os.path.join(root, filename)
                scanned_count += 1

                try:
                    file_info = os.stat(filepath)
                    if file_info.st_size >= min_size_bytes:
                        modified_time = datetime.fromtimestamp(
                            file_info.st_mtime
                        ).strftime('%Y-%m-%d %H:%M')
                        accessed_time = datetime.fromtimestamp(
                            file_info.st_atime
                        ).strftime('%Y-%m-%d %H:%M')

                        # 计算文件价值评分
                        score, reasons = calculate_file_score(filepath, file_info)

                        results.append((
                            filepath,
                            file_info.st_size,
                            modified_time,
                            accessed_time,
                            score,
                            reasons
                        ))
                except (OSError, PermissionError):
                    # 跳过无法访问的文件
                    continue

                if progress_callback and scanned_count % 100 == 0:
                    progress_callback(scanned_count)

    except Exception as e:
        print(f"扫描出错: {e}")

    # 按文件大小降序排序
    results.sort(key=lambda x: x[1], reverse=True)
    return results


def calculate_file_score(filepath, file_info):
    """
    计算文件的"保留价值"评分 (0-100)

    分数越高，越建议保留
    分数越低，越建议删除

    考虑因素：
    1. 最后访问时间（很久没访问的建议删除）
    2. 文件类型（工作文档>媒体文件>缓存/临时文件）
    3. 是否在重要目录
    4. 是否有版本信息（正版软件>不明来源）
    """
    score = 50  # 基础分
    reasons = []

    now = datetime.now()
    try:
        last_access = datetime.fromtimestamp(file_info.st_atime)
        days_since_access = (now - last_access).days
    except:
        days_since_access = 0

    # 1. 根据最后访问时间调整分数
    if days_since_access > 365:
        score -= 30
        reasons.append(f'超过1年未访问 (-30)')
    elif days_since_access > 180:
        score -= 20
        reasons.append(f'超过半年未访问 (-20)')
    elif days_since_access > 90:
        score -= 10
        reasons.append(f'超过3个月未访问 (-10)')
    elif days_since_access > 30:
        score -= 5
        reasons.append(f'超过1个月未访问 (-5)')
    elif days_since_access <= 7:
        score += 10
        reasons.append(f'最近1周内访问 (+10)')

    # 2. 根据文件类型调整分数
    ext = os.path.splitext(filepath)[1].lower()

    # 低价值文件（建议删除）
    low_value_exts = {
        '.tmp': -30, '.cache': -25, '.bak': -20, '.old': -20,
        '.log': -15, '.swp': -20, '.~': -15,
    }
    if ext in low_value_exts:
        score += low_value_exts[ext]
        reasons.append(f'临时/缓存文件 ({low_value_exts[ext]})')

    # 高价值文件（建议保留）
    high_value_exts = {
        '.doc': 15, '.docx': 15, '.xls': 15, '.xlsx': 15,
        '.ppt': 15, '.pptx': 15, '.pdf': 15,
        '.txt': 10, '.md': 10, '.csv': 10,
        '.py': 15, '.js': 10, '.java': 15, '.c': 15, '.cpp': 15,
        '.psd': 20, '.ai': 20, '.skp': 20,
    }
    if ext in high_value_exts:
        score += high_value_exts[ext]
        reasons.append(f'工作/项目文件 (+{high_value_exts[ext]})')

    # 媒体文件（中等价值）
    media_exts = {'.mp4', '.avi', '.mkv', '.mov', '.mp3', '.wav', '.flac', '.jpg', '.png', '.gif', '.bmp'}
    if ext in media_exts:
        if days_since_access > 90:
            score -= 5
            reasons.append('旧媒体文件可能可删除 (-5)')

    # 3. 根据路径调整分数
    filepath_lower = filepath.lower()

    # 重要目录（建议保留）
    important_paths = ['\\documents', '\\desktop', '\\workspace', '\\project', '\\code', '\\work']
    for imp in important_paths:
        if imp in filepath_lower:
            score += 15
            reasons.append('在工作目录 (+15)')
            break

    # 可疑目录（建议检查）
    suspicious_paths = ['\\downloads\\', '\\temp\\', '\\cache\\']
    for sus in suspicious_paths:
        if sus in filepath_lower:
            score -= 10
            reasons.append('在下载/缓存目录 (-10)')
            break

    # 4. 系统文件安全检查
    system_paths = ['\\windows\\', '\\program files', '\\programdata\\']
    for sp in system_paths:
        if sp in filepath_lower:
            if not ext in {'.exe', '.dll', '.sys'}:
                score -= 5
                reasons.append('系统目录中的非系统文件 (-5)')
            break

    # 5. 有版本信息的文件更可信
    try:
        info = get_file_info(filepath)
        if info.get('company') and info.get('product'):
            score += 5
            reasons.append('有版本信息 (+5)')
    except:
        pass

    # 确保分数在 0-100 范围内
    score = max(0, min(100, score))

    # 生成建议
    if score >= 70:
        suggestion = '建议保留'
    elif score >= 40:
        suggestion = '可考虑删除'
    else:
        suggestion = '建议删除'

    reasons.append(f'总分: {score} ({suggestion})')

    return score, reasons


def format_size(size_bytes):
    """将字节转换为人类可读格式"""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size_bytes < 1024:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.2f} PB"