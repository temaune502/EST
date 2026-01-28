import os
import shutil
import zipfile
import tarfile
import gzip
# ===== СТИСНЕННЯ / РОЗПАКУВАННЯ =====

# ZIP
def zip_compress(files: list[str], archive_name: str) -> None:
    """Створює ZIP-архів з переданих файлів."""
    with zipfile.ZipFile(archive_name, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for file in files:
            zipf.write(file, arcname=os.path.basename(file))

def zip_extract(archive_name: str, dest_folder: str) -> None:
    """Розпаковує ZIP-архів у вказану папку."""
    with zipfile.ZipFile(archive_name, 'r') as zipf:
        zipf.extractall(dest_folder)

# TAR
def tar_compress(files: list[str], archive_name: str, mode: str = "w:gz") -> None:
    """Створює TAR-архів (gzip/bzip2/xz)."""
    with tarfile.open(archive_name, mode) as tar:
        for file in files:
            tar.add(file, arcname=os.path.basename(file))

def tar_extract(archive_name: str, dest_folder: str) -> None:
    """Розпаковує TAR-архів."""
    with tarfile.open(archive_name, 'r') as tar:
        tar.extractall(dest_folder)

# GZIP
def gzip_compress(file_path: str, output_path: str | None = None) -> None:
    """Стискає один файл у .gz."""
    if output_path is None:
        output_path = file_path + '.gz'
    
    with open(file_path, 'rb') as f_in:
        with gzip.open(output_path, 'wb') as f_out:
            shutil.copyfileobj(f_in, f_out)

def gzip_decompress(file_path: str, output_path: str | None = None) -> None:
    """Розпаковує .gz файл."""
    if output_path is None:
        output_path = os.path.splitext(file_path)[0]
    
    with gzip.open(file_path, 'rb') as f_in:
        with open(output_path, 'wb') as f_out:
            shutil.copyfileobj(f_in, f_out)

# УНІВЕРСАЛЬНІ ФУНКЦІЇ
def detect_archive_type(file_path: str) -> str:
    """Визначає тип архіву (zip, tar, gz)."""
    ext = os.path.splitext(file_path)[1].lower()
    
    if ext == '.zip':
        return 'zip'
    elif ext in ('.tar', '.gz', '.bz2', '.xz') or file_path.lower().endswith(('.tar.gz', '.tgz', '.tar.bz2', '.tbz', '.tar.xz', '.txz')):
        return 'tar' if '.tar' in file_path.lower() else 'gzip'
    else:
        raise ValueError(f"Непідтримуваний тип архіву: {file_path}")

def compress_auto(files: list[str], archive_name: str, format: str = "zip") -> None:
    """Універсальна функція стиснення (zip/tar/gzip)."""
    if format == "zip":
        zip_compress(files, archive_name)
    elif format == "tar":
        tar_compress(files, archive_name)
    elif format == "gzip":
        if len(files) != 1:
            raise ValueError("Gzip підтримує лише один файл")
        gzip_compress(files[0], archive_name)
    else:
        raise ValueError(f"Непідтримуваний формат: {format}")

def extract_auto(archive_name: str, dest_folder: str) -> None:
    """Автоматично визначає тип і розпаковує."""
    archive_type = detect_archive_type(archive_name)
    
    if archive_type == 'zip':
        zip_extract(archive_name, dest_folder)
    elif archive_type == 'tar':
        tar_extract(archive_name, dest_folder)
    elif archive_type == 'gzip':
        output_path = os.path.join(dest_folder, os.path.basename(archive_name).rstrip('.gz'))
        gzip_decompress(archive_name, output_path)
    else:
        raise ValueError(f"Невідомий тип архіву: {archive_type}")