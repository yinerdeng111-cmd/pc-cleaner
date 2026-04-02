import os
import shutil
from datetime import datetime, timedelta


def get_temp_files(progress_callback=None):
    """
    获取系统中的临时文件列表

    Returns:
        临时文件列表 [(path, size_bytes, category), ...]
    """
    temp_files = []
    categories = {
        'user_temp': os.environ.get('TEMP', ''),
        'system_temp': os.environ.get('WINDIR', 'C:\\Windows') + '\\Temp',
        'browser_cache': _get_browser_cache_paths(),
        'log_files': None,  # 单独处理
        'recycle_bin': 'RECYCLE_BIN',  # 特殊处理
    }

    # 扫描用户临时目录
    user_temp = categories['user_temp']
    if user_temp and os.path.exists(user_temp):
        temp_files.extend(_scan_directory(user_temp, 'user_temp', progress_callback))

    # 扫描系统临时目录
    system_temp = categories['system_temp']
    if system_temp and os.path.exists(system_temp):
        temp_files.extend(_scan_directory(system_temp, 'system_temp', progress_callback))

    # 扫描浏览器缓存
    for cache_path in categories['browser_cache']:
        if os.path.exists(cache_path):
            temp_files.extend(_scan_directory(cache_path, 'browser_cache', progress_callback))

    return temp_files


def _get_browser_cache_paths():
    """获取各浏览器的缓存目录路径"""
    appdata = os.environ.get('APPDATA', '')
    localappdata = os.environ.get('LOCALAPPDATA', '')
    paths = []

    if localappdata:
        # Chrome
        chrome_cache = os.path.join(localappdata, 'Google', 'Chrome', 'User Data', 'Default', 'Cache')
        if os.path.exists(chrome_cache):
            paths.append(chrome_cache)
        # Edge
        edge_cache = os.path.join(localappdata, 'Microsoft', 'Edge', 'User Data', 'Default', 'Cache')
        if os.path.exists(edge_cache):
            paths.append(edge_cache)
        # Firefox
        firefox_path = os.path.join(localappdata, 'Mozilla', 'Firefox', 'Profiles')
        if os.path.exists(firefox_path):
            for profile in os.listdir(firefox_path):
                cache = os.path.join(firefox_path, profile, 'cache2')
                if os.path.exists(cache):
                    paths.append(cache)

    return paths


def _scan_directory(directory, category, progress_callback=None):
    """扫描目录中的所有文件"""
    files = []
    try:
        for root, dirs, filenames in os.walk(directory):
            # 跳过子目录中的隐藏目录
            dirs[:] = [d for d in dirs if not d.startswith('.')]

            for filename in filenames:
                filepath = os.path.join(root, filename)
                try:
                    file_info = os.stat(filepath)
                    files.append((filepath, file_info.st_size, category))
                except (OSError, PermissionError):
                    continue
    except (OSError, PermissionError):
        pass
    return files


def clean_files(file_paths, progress_callback=None):
    """
    删除指定的文件

    Args:
        file_paths: 要删除的文件路径列表
        progress_callback: 进度回调函数

    Returns:
        (成功数量, 失败数量, 释放空间字节数)
    """
    success_count = 0
    fail_count = 0
    freed_bytes = 0

    for i, filepath in enumerate(file_paths):
        try:
            if filepath == 'RECYCLE_BIN':
                # 跳过回收站标识
                continue
            if os.path.exists(filepath):
                file_size = os.path.getsize(filepath)
                os.remove(filepath)
                success_count += 1
                freed_bytes += file_size
        except (OSError, PermissionError) as e:
            fail_count += 1
            print(f"删除失败 {filepath}: {e}")

        if progress_callback:
            progress_callback(i + 1, len(file_paths))

    return success_count, fail_count, freed_bytes


def get_log_files(drive, days_old=7, progress_callback=None):
    """
    获取指定天数之前的日志文件

    Args:
        drive: 驱动器路径
        days_old: 只获取多少天之前的日志文件

    Returns:
        日志文件列表 [(path, size_bytes, modified_time), ...]
    """
    log_files = []
    cutoff_time = datetime.now() - timedelta(days=days_old)

    for root, dirs, files in os.walk(drive):
        dirs[:] = [d for d in dirs if not d.startswith('.')
                  and d not in ('Windows', '$RECYCLE.BIN', 'System Volume Information')]

        for filename in files:
            if filename.endswith('.log') or filename.endswith('.tmp'):
                filepath = os.path.join(root, filename)
                try:
                    file_info = os.stat(filepath)
                    modified_time = datetime.fromtimestamp(file_info.st_mtime)
                    if modified_time < cutoff_time:
                        log_files.append((
                            filepath,
                            file_info.st_size,
                            modified_time.strftime('%Y-%m-%d %H:%M')
                        ))
                except (OSError, PermissionError):
                    continue

    return log_files