import os
import shutil


def get_disk_usage(drive=None):
    """
    获取磁盘使用情况

    Args:
        drive: 驱动器路径，如 'C:\\'。如果为 None，则返回所有驱动器

    Returns:
        磁盘信息字典 {"total": bytes, "used": bytes, "free": bytes, "percent": float}
        或所有驱动器的列表
    """
    if drive:
        return _get_drive_usage(drive)
    else:
        return get_all_drives_usage()


def _get_drive_usage(drive):
    """
    获取指定驱动器的使用情况

    Args:
        drive: 驱动器路径

    Returns:
        磁盘信息字典
    """
    try:
        usage = shutil.disk_usage(drive)
        return {
            'drive': drive,
            'total': usage.total,
            'used': usage.used,
            'free': usage.free,
            'percent': (usage.used / usage.total * 100) if usage.total > 0 else 0
        }
    except Exception as e:
        print(f"获取磁盘使用情况失败 {drive}: {e}")
        return None


def get_all_drives_usage():
    """
    获取所有可用驱动器的使用情况

    Returns:
        驱动器信息列表
    """
    drives = []

    # Windows 驱动器
    for letter in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
        drive = f'{letter}:\\'
        if os.path.exists(drive):
            usage = _get_drive_usage(drive)
            if usage:
                drives.append(usage)

    return drives


def format_size(size_bytes):
    """将字节转换为人类可读格式"""
    if size_bytes is None:
        return "N/A"

    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size_bytes < 1024:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.2f} PB"