import hashlib
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List


CHUNK_SIZE = 65_536  # 64 KB por leitura para não sobrecarregar a RAM

CATEGORIES: Dict[str, set] = {
    "Imagens": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".bmp", ".ico"},
    "Documentos": {".pdf", ".doc", ".docx", ".txt", ".md", ".odt", ".rtf", ".pptx"},
    "Planilhas_e_Dados": {".csv", ".xlsx", ".xls", ".json", ".xml", ".sql", ".parquet"},
    "Videos": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm"},
    "Audios": {".mp3", ".wav", ".flac", ".ogg", ".m4a"},
    "Compactados": {".zip", ".rar", ".7z", ".tar", ".gz"},
    "Codigo": {".py", ".js", ".ts", ".html", ".css", ".java", ".c", ".cpp", ".go"},
    "Instaladores": {".exe", ".msi", ".deb", ".dmg", ".apk"},
}

EXTENSION_TO_CATEGORY: Dict[str, str] = {
    ext: category
    for category, extensions in CATEGORIES.items()
    for ext in extensions
}


@dataclass
class ScanReport:
    files_scanned: int = 0
    files_hashed: int = 0
    duplicate_groups: List[List[Path]] = field(default_factory=list)
    duplicates_to_quarantine: List[Path] = field(default_factory=list)
    bytes_recoverable: int = 0


def categorize_file(file_path: Path) -> str:
    return EXTENSION_TO_CATEGORY.get(file_path.suffix.lower(), "Outros")


def compute_sha256(file_path: Path, chunk_size: int = CHUNK_SIZE) -> str:
    hasher = hashlib.sha256()
    with file_path.open("rb") as f:
        while chunk := f.read(chunk_size):
            hasher.update(chunk)
    return hasher.hexdigest()


def format_bytes(num_bytes: int) -> str:
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{num_bytes} B"


def scan_directory(target_dir: Path) -> ScanReport:
    """
    Analisa os arquivos no nível principal da pasta e detecta duplicatas reais
    usando pré-filtragem por tamanho antes de calcular SHA-256.
    """
    report = ScanReport()
    files = [
        item for item in target_dir.iterdir()
        if item.is_file() and not item.name.startswith(".")
    ]
    report.files_scanned = len(files)

    # Fase 1: agrupa por tamanho exato em bytes (custo quase zero)
    by_size: Dict[int, List[Path]] = defaultdict(list)
    for file_path in files:
        try:
            size = file_path.stat().st_size
            if size > 0:
                by_size[size].append(file_path)
        except OSError:
            continue

    # Fase 2: calcula SHA-256 APENAS para arquivos que empataram em tamanho
    for size, candidates in by_size.items():
        if len(candidates) < 2:
            continue

        by_hash: Dict[str, List[Path]] = defaultdict(list)
        for file_path in candidates:
            try:
                digest = compute_sha256(file_path)
                report.files_hashed += 1
                by_hash[digest].append(file_path)
            except OSError:
                continue

        for same_files in by_hash.values():
            if len(same_files) > 1:
                ordered = sorted(
                    same_files,
                    key=lambda p: (p.stat().st_mtime, len(p.name), p.name),
                )
                report.duplicate_groups.append(ordered)
                copies = ordered[1:]
                report.duplicates_to_quarantine.extend(copies)
                report.bytes_recoverable += size * len(copies)

    return report
