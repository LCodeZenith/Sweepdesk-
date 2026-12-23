import tempfile
import unittest
from pathlib import Path

from app.database import HistoryDatabase
from app.organizer import QUARANTINE_FOLDER, build_plan, execute_plan, undo_last_session
from app.scanner import categorize_file, scan_directory


class TestSweepDesk(unittest.TestCase):
    def test_categorize_file(self):
        self.assertEqual(categorize_file(Path("relatorio.PDF")), "Documentos")
        self.assertEqual(categorize_file(Path("foto.png")), "Imagens")
        self.assertEqual(categorize_file(Path("desconhecido.xyz")), "Outros")

    def test_duplicate_detection_optimizes_hashing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "original.txt").write_bytes(b"conteudo repetido 12345")
            (root / "copia_camuflada.txt").write_bytes(b"conteudo repetido 12345")
            (root / "unico.txt").write_bytes(b"curto")

            report = scan_directory(root)

            self.assertEqual(report.files_scanned, 3)
            self.assertEqual(report.files_hashed, 2)
            self.assertEqual(len(report.duplicates_to_quarantine), 1)
            self.assertEqual(report.bytes_recoverable, len(b"conteudo repetido 12345"))

    def test_execute_and_undo_restores_exact_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = root / "test_history.db"
            work_dir = root / "bagunca"
            work_dir.mkdir()

            (work_dir / "doc1.pdf").write_bytes(b"PDF_CONTEUDO_A")
            (work_dir / "doc1_copia.pdf").write_bytes(b"PDF_CONTEUDO_A")
            (work_dir / "dados.csv").write_bytes(b"a,b\n1,2\n")

            db = HistoryDatabase(db_path=db_path)
            plan = build_plan(work_dir, isolate_duplicates=True)
            moved, errors = execute_plan(plan, db)

            self.assertEqual(moved, 3)
            self.assertEqual(errors, [])
            self.assertTrue((work_dir / QUARANTINE_FOLDER).exists())
            self.assertTrue((work_dir / "Planilhas_e_Dados" / "dados.csv").exists())

            restored, undo_errors = undo_last_session(db)

            self.assertEqual(restored, 3)
            self.assertEqual(undo_errors, [])
            self.assertTrue((work_dir / "doc1.pdf").exists())
            self.assertTrue((work_dir / "doc1_copia.pdf").exists())
            self.assertTrue((work_dir / "dados.csv").exists())
            self.assertFalse((work_dir / QUARANTINE_FOLDER).exists())


if __name__ == "__main__":
    unittest.main()
