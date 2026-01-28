import hashlib
from typing import Union

# ===== ХЕШУВАННЯ =====

def hash_md5(data: Union[bytes, str]) -> str:
    """Обчислює MD5-хеш."""
    if isinstance(data, str):
        data = data.encode('utf-8')
    return hashlib.md5(data).hexdigest()

def hash_sha1(data: Union[bytes, str]) -> str:
    """Обчислює SHA1-хеш."""
    if isinstance(data, str):
        data = data.encode('utf-8')
    return hashlib.sha1(data).hexdigest()

def hash_sha256(data: Union[bytes, str]) -> str:
    """Обчислює SHA256-хеш."""
    if isinstance(data, str):
        data = data.encode('utf-8')
    return hashlib.sha256(data).hexdigest()

def hash_sha512(data: Union[bytes, str]) -> str:
    """Обчислює SHA512-хеш."""
    if isinstance(data, str):
        data = data.encode('utf-8')
    return hashlib.sha512(data).hexdigest()

def file_hash(path: str, algorithm: str = "sha256", chunk_size: int = 8192) -> str:
    """Рахує хеш файлу (MD5, SHA1, SHA256, SHA512)."""
    # Вибір алгоритму
    hash_func = {
        "md5": hashlib.md5,
        "sha1": hashlib.sha1,
        "sha256": hashlib.sha256,
        "sha512": hashlib.sha512
    }.get(algorithm.lower())
    
    if not hash_func:
        raise ValueError(f"Непідтримуваний алгоритм: {algorithm}")
    
    # Обчислення хешу блоками
    hasher = hash_func()
    with open(path, 'rb') as f:
        while chunk := f.read(chunk_size):
            hasher.update(chunk)
    return hasher.hexdigest()


