import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Set, Tuple

from app.database import HistoryDatabase
from app.scanner import ScanReport, categorize_file, scan_directory


QUARANTINE_FOLDER = "_Duplicatas_Quarentena"


@dataclass
class PlannedMove:
    source: Path
    destination: Path
    reason: str


@dataclass
class OrganizationPlan:
    target_dir: Path
    scan_report: ScanReport
    moves: List[PlannedMove] = field(default_factory=list)


def resolve_conflict(dest_path: Path, reserved: Set[Path]) -> Path:
    """Evita sobrescrever arquivos existentes adicionando sufixo (1), (2), ..."""
    candidate = dest_path
    counter = 1
    while candidate.exists() or candidate in reserved:
        candidate = dest_path.with_name(f"{dest_path.stem} ({counter}){dest_path.suffix}")
        counter += 1
    reserved.add(candidate)
    return candidate


def build_plan(target_dir: Path, isolate_duplicates: bool = True) -> OrganizationPlan:
    target_dir = Path(target_dir).resolve()
    scan_report = scan_directory(target_dir)
    duplicates_set = (
        set(scan_report.duplicates_to_quarantine) if isolate_duplicates else set()
    )

    reserved_paths: Set[Path] = set()
    planned_moves: List[PlannedMove] = []

    files = sorted(
        (
            item for item in target_dir.iterdir()
            if item.is_file() and not item.name.startswith(".")
        ),
        key=lambda p: p.name.lower(),
    )

    for file_path in files:
        if file_path in duplicates_set:
            dest_folder = target_dir / QUARANTINE_FOLDER
            reason = "Duplicata (SHA-256)"
        else:
            category = categorize_file(file_path)
            dest_folder = target_dir / category
            reason = f"Categoria: {category}"

        dest_path = resolve_conflict(dest_folder / file_path.name, reserved_paths)
        planned_moves.append(PlannedMove(source=file_path, destination=dest_path, reason=reason))

    return OrganizationPlan(
        target_dir=target_dir,
        scan_report=scan_report,
        moves=planned_moves,
    )


def execute_plan(plan: OrganizationPlan, db: HistoryDatabase) -> Tuple[int, List[str]]:
    completed_moves: List[Tuple[str, str]] = []
    errors: List[str] = []

    for item in plan.moves:
        try:
            item.destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(item.source), str(item.destination))
            completed_moves.append((str(item.source), str(item.destination)))
        except OSError as exc:
            errors.append(f"Erro ao mover {item.source.name}: {exc}")

    if completed_moves:
        db.record_session(
            target_dir=str(plan.target_dir),
            moves=completed_moves,
            bytes_recoverable=plan.scan_report.bytes_recoverable,
        )

    return len(completed_moves), errors


def undo_last_session(db: HistoryDatabase) -> Tuple[int, List[str]]:
    session = db.get_last_active_session()
    if not session:
        return 0, ["Nenhuma sessão recente disponível para desfazer."]

    moves = db.get_session_moves(session["id"])
    target_root = Path(session["target_dir"]).resolve()
    restored = 0
    errors: List[str] = []
    touched_folders: Set[Path] = set()

    for move in moves:
        src = Path(move["source_path"])
        dst = Path(move["dest_path"])

        if not dst.exists():
            errors.append(f"Arquivo não encontrado no destino: {dst.name}")
            continue

        try:
            src.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(dst), str(src))
            touched_folders.add(dst.parent)
            restored += 1
        except OSError as exc:
            errors.append(f"Falha ao restaurar {dst.name}: {exc}")

    for folder in touched_folders:
        if folder.resolve() != target_root:
            try:
                folder.rmdir()
            except OSError:
                pass

    db.mark_session_undone(session["id"])
    return restored, errors
