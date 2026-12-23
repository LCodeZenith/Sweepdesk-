import sys
from pathlib import Path
from typing import Optional


BASE_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent.parent
)


def create_demo_folder(base_dir: Optional[Path] = None) -> Path:
    root = base_dir or (BASE_DIR / "pasta_demo_baguncada")
    root.mkdir(parents=True, exist_ok=True)

    fatura_conteudo = b"%PDF-1.4\nFatura mensal de servicos - conteudo identico para teste SHA-256\n" * 400
    foto_conteudo = b"\x89PNG\r\n\x1a\nIMAGEM_FAKE_BYTES_IDENTICOS" * 1200

    sample_files = {
        "fatura_janeiro.pdf": fatura_conteudo,
        "copia_fatura_final_v2.pdf": fatura_conteudo,
        "comprovante_antigo.pdf": fatura_conteudo,
        "foto_viagem.png": foto_conteudo,
        "IMG_2026_BACKUP.png": foto_conteudo,
        "vendas_2026.csv": b"mes,receita\njan,12000\nfev,15400\n",
        "script_automacao.py": b"print('Hello SweepDesk!')\n",
        "backup_projeto.zip": b"PK\x03\x04conteudo_compactado_demo",
        "anotacoes_reuniao.txt": b"Discutir arquitetura e testes unitarios.\n",
        "arquivo_desconhecido.xyz": b"extensao fora das categorias padrao",
    }

    for filename, content in sample_files.items():
        (root / filename).write_bytes(content)

    return root
