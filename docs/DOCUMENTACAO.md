# Documentação do SweepDesk

Eu criei o **SweepDesk** como um aplicativo desktop nativo em Python para organizar pastas bagunçadas (como `Downloads`) e encontrar arquivos duplicados pelo conteúdo real (hash **SHA-256**), mesmo quando eles têm nomes diferentes.

Para manter o código limpo, fácil de testar e simples de alterar, eu separei o projeto em camadas bem definidas: **interface** (`gui.py`), **análise de arquivos** (`scanner.py`), **movimentação e rollback** (`organizer.py`), **banco de dados local** (`database.py`), **gerador de teste** (`demo.py`) e **testes automatizados** (`test_sweepdesk.py`).

---

## Visão geral de como tudo se conversa

Quando eu abro o programa, o fluxo funciona assim:

1. O `main.py` abre a janela (`app/gui.py`).
2. Quando eu clico em **Simular** ou **Organizar**, a interface dispara uma **Thread separada** para não travar a tela.
3. Essa Thread chama o `organizer.py`, que usa o `scanner.py` para ler a pasta, categorizar os arquivos e achar duplicatas por SHA-256.
4. Quando eu mando **Organizar de verdade**, o `organizer.py` move os arquivos e salva cada movimentação no SQLite através do `database.py`.
5. Quando eu clico em **Desfazer Última**, o `organizer.py` lê a última sessão salva no SQLite e devolve tudo para o lugar original.
6. Tudo o que acontece na Thread volta para a interface através de uma fila (`queue.Queue`), para atualizar os cards, a barra de progresso e o log com segurança.

---

## 1. `main.py` — A porta de entrada

Esse é o menor arquivo do projeto e eu deixei ele enxuto de propósito.

- **`from app.gui import SweepDeskApp`**: importa a classe principal da janela.
- **`if __name__ == "__main__":`**: garante que a janela só vai abrir se eu executar o `main.py` diretamente (e não quando outro arquivo ou teste importar módulos do projeto).
- **`app = SweepDeskApp()` e `app.mainloop()`**: cria a janela e inicia o loop de eventos do CustomTkinter, que fica escutando cliques e mantendo o programa aberto até eu fechar.

---

## 2. `app/database.py` — Memória e histórico no SQLite

Esse arquivo é o que torna o botão **Desfazer Última** possível, mesmo se eu fechar o programa e abrir outro dia.

### Caminho inteligente (`BASE_DIR` e `DEFAULT_DB_PATH`)
- Eu uso `getattr(sys, "frozen", False)` para descobrir se o programa está rodando via Python normal ou compilado como `.exe` pelo PyInstaller.
- Se estiver rodando como `.exe`, eu salvo o arquivo `sweepdesk_history.db` na mesma pasta do `SweepDesk.exe` (`sys.executable`). Se estiver rodando pelo código, salvo na raiz do projeto. Assim o histórico nunca se perde em pastas temporárias.

### Classe `HistoryDatabase`
- **`__init__` e `_connect`**: guarda o caminho do banco e abre conexões com `sqlite3.Row`. Eu ativei `sqlite3.Row` para conseguir acessar as colunas pelo nome (tipo `session["target_dir"]`) em vez de usar índices confusos (`session[1]`).
- **`_init_tables`**: cria duas tabelas automaticamente na primeira vez que o app abre:
  - **`sessions`**: guarda o resumo de cada organização (pasta alvo, data/hora, quantos arquivos foram movidos, quantos bytes de duplicatas existiam e a flag `undone`, que começa em `0`).
  - **`moves`**: guarda o passo a passo de cada arquivo movido (`source_path` → `dest_path`) ligado à sua sessão por uma chave estrangeira (`session_id`).
- **`record_session`**: salva uma nova linha em `sessions`, pega o `id` gerado (`cursor.lastrowid`) e grava todas as movimentações de uma vez com `executemany`.
- **`get_last_active_session`**: busca a sessão mais recente que ainda não foi desfeita (`WHERE undone = 0 ORDER BY id DESC LIMIT 1`).
- **`get_session_moves`**: traz todos os arquivos daquela sessão em ordem reversa (`ORDER BY id DESC`) para desfazer do último para o primeiro.
- **`mark_session_undone`**: muda `undone` para `1` depois do rollback, evitando que o sistema tente desfazer a mesma sessão duas vezes.

---

## 3. `app/scanner.py` — O cérebro de análise e SHA-256

Aqui fica a parte mais forte de performance e algoritmos do projeto.

### Constantes e categorização
- **`CHUNK_SIZE = 65_536`**: define que eu leio os arquivos em pedaços de **64 KB**. Eu fiz isso para que o programa nunca estoure a memória RAM, mesmo se encontrar um vídeo ou backup de 10 GB.
- **`CATEGORIES` e `EXTENSION_TO_CATEGORY`**: eu escrevi as categorias num dicionário fácil de ler (`Imagens`, `Documentos`, `Codigo`, etc.), mas na linha de baixo eu inverto esse dicionário automaticamente para mapear `extensão -> categoria` (ex: `".pdf": "Documentos"`). Assim, descobrir a categoria de um arquivo tem busca instantânea (`O(1)`).
- **`categorize_file`**: pega a extensão do arquivo em minúsculo (`file_path.suffix.lower()`) e devolve a categoria. Se não conhecer a extensão, devolve `"Outros"`.

### Funções auxiliares e `ScanReport`
- **`ScanReport` (`@dataclass`)**: é um objeto simples que funciona como um boletim da varredura. Ele guarda quantos arquivos foram analisados (`files_scanned`), quantos precisaram de hash (`files_hashed`), os grupos de duplicatas, a lista do que vai para quarentena e o espaço recuperável em bytes.
- **`compute_sha256`**: abre o arquivo em modo binário (`"rb"`) e vai alimentando o `hashlib.sha256()` em blocos de 64 KB. No final, retorna a assinatura hexadecimal do conteúdo do arquivo.
- **`format_bytes`**: transforma um número bruto como `1048576` em texto legível (`1.0 MB`) para mostrar nos cards da interface.

### A otimização de 2 fases em `scan_directory`
1. **Fase 1 (filtro por tamanho):** eu pego todos os arquivos soltos da pasta (ignorando subpastas e arquivos ocultos que começam com `.`) e agrupo num dicionário pelo tamanho exato em bytes (`stat().st_size`). Arquivos com tamanho único já são descartados aqui com custo quase zero.
2. **Fase 2 (SHA-256 só nos empatados):** eu só calculo `compute_sha256` quando `len(candidates) >= 2`. Para cada grupo com o mesmo hash, eu ordeno por `(data de modificação, tamanho do nome, nome)` para manter o arquivo mais antigo (ou de nome mais limpo) como o **original**, e envio as cópias (`ordered[1:]`) para `duplicates_to_quarantine`.

---

## 4. `app/organizer.py` — Planejador, executor e rollback

Eu separei o ato de **planejar** do ato de **mover** porque assim o modo **Simulação (Dry-Run)** e a **Execução real** usam exatamente a mesma lógica.

- **`QUARANTINE_FOLDER`**: define a pasta `_Duplicatas_Quarentena` onde as cópias duplicadas ficam isoladas com segurança (sem apagar nada automaticamente).
- **`PlannedMove` e `OrganizationPlan`**: representam o plano de ação antes de tocar no disco.
- **`resolve_conflict`**: evita sobrescrever arquivos existentes adicionando sufixos ` (1)`, ` (2)`, etc.
- **`build_plan`**: chama `scan_directory` e monta a prévia de movimentações sem alterar nada no disco.
- **`execute_plan`**: cria as subpastas necessárias, move os arquivos com `shutil.move`, trata erros de permissão/arquivo aberto sem travar o resto do lote e salva a sessão no SQLite.
- **`undo_last_session`**: devolve todos os arquivos da última sessão para o caminho original, remove subpastas criadas que ficaram vazias e marca a sessão como desfeita.

---

## 5. `app/demo.py` — Ambiente seguro de testes em 1 clique

Cria a pasta `pasta_demo_baguncada` com 10 arquivos de exemplo (incluindo PDFs e PNGs com nomes diferentes mas conteúdo binário idêntico) para testar todas as funcionalidades com segurança.

---

## 6. `app/gui.py` — Interface Desktop sem travamentos

Construída em tema escuro com `customtkinter`, dividida em 5 blocos (cabeçalho, seletor de pasta, botões de ação, cards de KPI e área de status/log).

Para evitar que a tela congele durante varreduras pesadas, as operações rodam em `threading.Thread(..., daemon=True)` e enviam os resultados de volta para a thread principal através de `queue.Queue`, lida a cada `100ms` pelo método `_poll_queue` com `self.after(...)`.

---

## 7. `tests/test_sweepdesk.py` — Testes automatizados

Usa `unittest` e `tempfile.TemporaryDirectory()` para testar sem sujar o disco:
1. **`test_categorize_file`**: valida a classificação de extensões e o fallback para `Outros`.
2. **`test_duplicate_detection_optimizes_hashing`**: comprova que arquivos com tamanho único não passam pelo cálculo SHA-256.
3. **`test_execute_and_undo_restores_exact_state`**: valida a organização completa e o rollback no SQLite.

---

## Guia rápido: onde mexer se eu quiser alterar algo

| O que eu quero mudar | Arquivo | Onde alterar |
| :--- | :--- | :--- |
| Adicionar nova extensão ou categoria | `app/scanner.py` | No dicionário `CATEGORIES` |
| Mudar o nome da pasta de duplicatas | `app/organizer.py` | Na constante `QUARANTINE_FOLDER` |
| Mudar o tamanho do bloco do SHA-256 | `app/scanner.py` | Na constante `CHUNK_SIZE` |
| Mudar tema claro/escuro ou cor principal | `app/gui.py` | `ctk.set_appearance_mode(...)` e `ctk.set_default_color_theme(...)` |
| Mudar tamanho inicial ou cores dos botões | `app/gui.py` | `self.geometry(...)` e `fg_color` / `hover_color` em `_build_ui` |
| Mudar arquivos da Pasta Demo | `app/demo.py` | Dicionário `sample_files` em `create_demo_folder` |
| Gerar 1 único `.exe` solto | `GERAR_EXE.bat` | Trocar `--onedir` por `--onefile` |
