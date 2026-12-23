# 🧹 SweepDesk

**Organizador inteligente de arquivos e detector de duplicatas por conteúdo binário (SHA-256) com sistema de Undo em SQLite.**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![CustomTkinter](https://img.shields.io/badge/GUI-CustomTkinter-1f6aa5?style=for-the-badge)
![SQLite](https://img.shields.io/badge/Database-SQLite3-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-unittest-22c55e?style=for-the-badge)
![Platform](https://img.shields.io/badge/Windows-.exe%20Nativo-0078D6?style=for-the-badge&logo=windows&logoColor=white)

> ⚠️ *Dica: tire um print da tela do SweepDesk após clicar em **⚡ Pasta Demo → 🔍 Simular**, salve como `assets/preview.png` e remova esta linha para a imagem aparecer automaticamente abaixo.*

![Preview do SweepDesk](assets/preview.png)

---

## 🎯 Sobre o Projeto

Pastas como `Downloads` e `Documentos` rapidamente viram um caos cheio de arquivos espalhados e cópias duplicadas com nomes diferentes (`fatura.pdf`, `fatura_final_v2.pdf`, `comprovante_antigo.pdf`).

O **SweepDesk** é um aplicativo desktop nativo em Python que analisa diretórios com segurança, organiza arquivos automaticamente por categoria, identifica **duplicatas reais pelo conteúdo binário (SHA-256)** e permite reverter qualquer organização em 1 clique graças ao histórico transacional salvo em **SQLite**.

---

## ✨ Funcionalidades

- **Categorização automática:** organiza arquivos em pastas (`Imagens`, `Documentos`, `Planilhas_e_Dados`, `Videos`, `Audios`, `Compactados`, `Codigo`, `Instaladores` e `Outros`).
- **Detecção de duplicatas por SHA-256:** encontra cópias exatas mesmo quando os arquivos possuem nomes totalmente diferentes e isola as cópias em `_Duplicatas_Quarentena` (mantendo o arquivo original intacto).
- **Modo Simulação (*Dry-Run*):** mostra a prévia completa de cada movimentação e o espaço recuperável antes de tocar em qualquer arquivo.
- **Rollback completo (*Desfazer Última*):** restaura todos os arquivos da última sessão para os caminhos exatos de origem e remove automaticamente pastas criadas que ficarem vazias.
- **Proteção contra sobrescrita:** resolve conflitos de nomes no destino automaticamente (`arquivo (1).pdf`, `arquivo (2).pdf`).
- **Pasta Demo em 1 clique:** gera um ambiente seguro de testes com arquivos variados e duplicatas camufladas para testar o app sem arriscar arquivos pessoais.
- **Zero dependência de navegador ou servidor:** roda localmente como aplicativo desktop ou executável `.exe` no Windows.

---

## 🧠 Decisões Técnicas e Engenharia

Este projeto foi construído com foco em performance, segurança de dados e arquitetura limpa:

1. **Pré-filtragem por tamanho antes do SHA-256:** calcular hash criptográfico de todos os arquivos de uma pasta gera I/O desnecessário. O motor (`scanner.py`) primeiro agrupa os arquivos pelo tamanho exato em bytes (custo quase nulo) e **só calcula SHA-256 quando dois ou mais arquivos empatam em tamanho**. O dashboard exibe em tempo real a economia obtida (`Arquivos Analisados` vs. `SHA-256 Calculados`).
2. **Leitura em *streaming* (blocos de 64 KB):** os arquivos são lidos em *chunks* fixos de `65.536 bytes`, mantendo o consumo de memória RAM constante (`O(1)`) mesmo ao processar vídeos ou backups de vários gigabytes.
3. **Interface responsiva com Multithreading + Fila (`queue.Queue`):** operações pesadas de disco rodam em *worker threads* separadas, comunicando eventos para a thread principal do CustomTkinter via fila consumida com `after()`. Isso garante *thread-safety* na GUI e impede travamentos de janela.
4. **Persistência de sessões com SQLite:** cada execução bem-sucedida grava uma sessão (`sessions`) e o mapeamento origem → destino (`moves`), viabilizando rollback confiável mesmo após fechar e reabrir o programa.
5. **Empacotamento inteligente (`--onedir` + `sys.frozen`):** os caminhos do banco SQLite e da pasta demo detectam automaticamente se o app está rodando via Python ou compilado via PyInstaller (`getattr(sys, "frozen", False)`), além de usar `--onedir` para abertura instantânea sem tempo de descompactação.

---

## 🏗️ Arquitetura e Estrutura

```text
sweepdesk/
├── app/
│   ├── database.py       # Camada de persistência SQLite (tabelas sessions e moves)
│   ├── scanner.py        # Categorização, pré-filtro por tamanho e hash SHA-256 em chunks
│   ├── organizer.py      # Planejador (Dry-Run), resolução de conflitos, execução e Undo
│   ├── demo.py           # Gerador de pasta de testes com duplicatas camufladas
│   └── gui.py            # Interface Desktop (CustomTkinter) + worker threads + queue
├── assets/               # Imagens e prints para o README
├── docs/
│   └── DOCUMENTACAO.md   # Explicação detalhada de cada bloco de código
├── tests/
│   └── test_sweepdesk.py # Testes unitários (categorização, otimização de hash e rollback)
├── main.py               # Ponto de entrada da aplicação
├── GERAR_EXE.bat         # Script automatizado para compilar o SweepDesk.exe no Windows
├── requirements.txt      # Dependência única externa (customtkinter)
├── LICENSE               # Licença MIT
└── README.md             # Apresentação do projeto
```

```text
[GUI CustomTkinter] ──(Thread)──▶ [scanner.py: Tamanho → SHA-256]
        ▲                                      │
        │ (queue.Queue)                        ▼
[Log / KPIs em Tempo Real] ◀── [organizer.py: Dry-Run / Move / Undo] ◀──▶ [SQLite]
```

---

## 📂 Categorias Suportadas

| Categoria | Extensões |
| :--- | :--- |
| **Imagens** | `.jpg`, `.jpeg`, `.png`, `.gif`, `.webp`, `.svg`, `.bmp`, `.ico` |
| **Documentos** | `.pdf`, `.doc`, `.docx`, `.txt`, `.md`, `.odt`, `.rtf`, `.pptx` |
| **Planilhas_e_Dados** | `.csv`, `.xlsx`, `.xls`, `.json`, `.xml`, `.sql`, `.parquet` |
| **Videos** | `.mp4`, `.mkv`, `.avi`, `.mov`, `.wmv`, `.webm` |
| **Audios** | `.mp3`, `.wav`, `.flac`, `.ogg`, `.m4a` |
| **Compactados** | `.zip`, `.rar`, `.7z`, `.tar`, `.gz` |
| **Codigo** | `.py`, `.js`, `.ts`, `.html`, `.css`, `.java`, `.c`, `.cpp`, `.go` |
| **Instaladores** | `.exe`, `.msi`, `.deb`, `.dmg`, `.apk` |
| **Outros** | Qualquer outra extensão |

---

## 🚀 Como Executar

### Opção 1 — Rodando pelo código-fonte (Python 3.10+)

```bash
# 1. Clone o repositório
git clone https://github.com/SEU-USUARIO/sweepdesk.git
cd sweepdesk

# 2. Crie e ative o ambiente virtual
python -m venv venv
venv\Scripts\activate      # Windows
# source venv/bin/activate # Linux / macOS

# 3. Instale a dependência
pip install -r requirements.txt

# 4. Inicie o aplicativo
python main.py
```

### Opção 2 — Gerar o executável `.exe` no Windows (1 clique)

Dê dois cliques em **`GERAR_EXE.bat`** na raiz do projeto (ou rode manualmente via PyInstaller):

```bash
pip install pyinstaller
pyinstaller --noconfirm --onedir --windowed --name SweepDesk --collect-all customtkinter main.py
```

O executável será gerado em `dist/SweepDesk/SweepDesk.exe`.

> **Teste rápido:** ao abrir o programa, clique em **⚡ Pasta Demo** → **🔍 Simular (Dry-Run)** → **🚀 Organizar Agora** → **↩ Desfazer Última** para ver o fluxo completo em segundos.

---

## 🧪 Testes Automatizados

Os testes validam a categorização de arquivos, a otimização de hash (garantindo que arquivos com tamanho único não passem pelo SHA-256) e o ciclo completo de execução + rollback no SQLite:

```bash
python -m unittest discover -s tests -v
```

Saída esperada:

```text
test_categorize_file (test_sweepdesk.TestSweepDesk) ... ok
test_duplicate_detection_optimizes_hashing (test_sweepdesk.TestSweepDesk) ... ok
test_execute_and_undo_restores_exact_state (test_sweepdesk.TestSweepDesk) ... ok

----------------------------------------------------------------------
Ran 3 tests in 0.010s
OK
```

---

## 📖 Documentação Interna

Para entender a lógica detalhada de cada módulo e como personalizar categorias, cores ou comportamento do executável, veja [`docs/DOCUMENTACAO.md`](docs/DOCUMENTACAO.md).

---

## 👨‍💻 Autor

Desenvolvido por **Lucas Barbosa Diniz**

[![GitHub](https://img.shields.io/badge/GitHub-100000?style=for-the-badge&logo=github&logoColor=white)](https://github.com/SEU-USUARIO)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-0077B5?style=for-the-badge&logo=linkedin&logoColor=white)](https://linkedin.com/in/SEU-LINKEDIN)
