import os
import hashlib
from collections import defaultdict


def find_duplicates(drive, progress_callback=None):
    """
    查找指定驱动器中的重复文件

    Args:
        drive: 驱动器路径，如 'C:\\' 或 'D:\\'
        progress_callback: 进度回调函数

    Returns:
        重复文件字典 {hash: [file_paths]}
    """
    # 第一阶段：按文件大小分组
    size_groups = defaultdict(list)
    scanned_count = 0

    for root, dirs, files in os.walk(drive):
        # 跳过系统目录
        dirs[:] = [d for d in dirs if not d.startswith('.')
                  and d not in ('Windows', '$RECYCLE.BIN', 'System Volume Information')]

        for filename in files:
            filepath = os.path.join(root, filename)
            try:
                file_info = os.stat(filepath)
                if file_info.st_size > 0:  # 跳过空文件
                    size_groups[file_info.st_size].append(filepath)
                scanned_count += 1
            except (OSError, PermissionError):
                continue

            if progress_callback and scanned_count % 100 == 0:
                progress_callback(scanned_count, stage=1)

    # 只保留有多个文件的 size 组（可能有重复）
    potential_duplicates = {
        size: paths for size, paths in size_groups.items()
        if len(paths) > 1
    }

    # 第二阶段：计算文件 hash
    duplicates = defaultdict(list)
    hash_groups = defaultdict(list)
    processed = 0
    total_to_check = sum(len(paths) for paths in potential_duplicates.values())

    for size, paths in potential_duplicates.items():
        for filepath in paths:
            try:
                file_hash = compute_file_hash(filepath)
                if file_hash:
                    hash_groups[file_hash].append(filepath)
                processed += 1
            except (OSError, PermissionError):
                continue

            if progress_callback and processed % 10 == 0:
                progress_callback(processed, total_to_check, stage=2)

    # 提取真正的重复文件（hash相同且有多个路径）
    for file_hash, paths in hash_groups.items():
        if len(paths) > 1:
            duplicates[file_hash] = paths

    return dict(duplicates)


def compute_file_hash(filepath, algorithm='md5'):
    """
    计算文件的 hash 值

    Args:
        filepath: 文件路径
        algorithm: 哈希算法，'md5' 或 'sha256'

    Returns:
        文件的哈希值（十六进制字符串），失败返回 None
    """
    hash_func = hashlib.md5() if algorithm == 'md5' else hashlib.sha256()

    try:
        with open(filepath, 'rb') as f:
            # 对于大文件，分块读取
            for chunk in iter(lambda: f.read(8192), b''):
                hash_func.update(chunk)
        return hash_func.hexdigest()
    except (OSError, PermissionError, MemoryError):
        return None