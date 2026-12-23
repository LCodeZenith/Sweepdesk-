import queue
import threading
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Optional

import customtkinter as ctk

from app.database import HistoryDatabase
from app.demo import create_demo_folder
from app.organizer import OrganizationPlan, build_plan, execute_plan, undo_last_session
from app.scanner import format_bytes


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class SweepDeskApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("SweepDesk — Organizador Inteligente & Detector SHA-256")
        self.geometry("920x660")
        self.minsize(780, 560)

        self.db = HistoryDatabase()
        self.ui_queue: queue.Queue = queue.Queue()
        self.current_plan: Optional[OrganizationPlan] = None
        self.is_busy = False

        self._build_ui()
        self._poll_queue()

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(20, 10))

        ctk.CTkLabel(
            header,
            text="SweepDesk",
            font=ctk.CTkFont(size=26, weight="bold"),
        ).pack(side="left")

        ctk.CTkLabel(
            header,
            text="Organização inteligente + Deduplicação por SHA-256 com Undo em SQLite",
            text_color="#94a3b8",
            font=ctk.CTkFont(size=13),
        ).pack(side="left", padx=(14, 0), pady=(6, 0))

        dir_frame = ctk.CTkFrame(self)
        dir_frame.pack(fill="x", padx=24, pady=8)

        self.dir_entry = ctk.CTkEntry(
            dir_frame,
            placeholder_text="Selecione uma pasta para analisar (ex: Downloads)...",
            height=38,
        )
        self.dir_entry.pack(side="left", fill="x", expand=True, padx=(12, 8), pady=12)

        self.btn_browse = ctk.CTkButton(
            dir_frame, text="📂 Escolher Pasta", width=140, height=38, command=self._choose_folder
        )
        self.btn_browse.pack(side="left", padx=(0, 8), pady=12)

        self.btn_demo = ctk.CTkButton(
            dir_frame,
            text="⚡ Pasta Demo",
            width=125,
            height=38,
            fg_color="#334155",
            hover_color="#475569",
            command=self._generate_demo,
        )
        self.btn_demo.pack(side="left", padx=(0, 12), pady=12)

        controls_frame = ctk.CTkFrame(self, fg_color="transparent")
        controls_frame.pack(fill="x", padx=24, pady=(4, 10))

        self.var_quarantine = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            controls_frame,
            text="Isolar arquivos duplicados (SHA-256) em quarentena",
            variable=self.var_quarantine,
        ).pack(side="left")

        self.btn_undo = ctk.CTkButton(
            controls_frame,
            text="↩ Desfazer Última",
            width=145,
            fg_color="#475569",
            hover_color="#64748b",
            command=self._run_undo,
        )
        self.btn_undo.pack(side="right", padx=(8, 0))

        self.btn_execute = ctk.CTkButton(
            controls_frame,
            text="🚀 Organizar Agora",
            width=155,
            fg_color="#16a34a",
            hover_color="#15803d",
            command=self._run_execute,
        )
        self.btn_execute.pack(side="right", padx=(8, 0))

        self.btn_simulate = ctk.CTkButton(
            controls_frame,
            text="🔍 Simular (Dry-Run)",
            width=165,
            command=self._run_simulation,
        )
        self.btn_simulate.pack(side="right")

        kpi_frame = ctk.CTkFrame(self, fg_color="transparent")
        kpi_frame.pack(fill="x", padx=24, pady=(2, 10))
        kpi_frame.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="kpi")

        self.kpi_scanned = self._create_kpi_card(kpi_frame, 0, "Arquivos Analisados", "0")
        self.kpi_hashed = self._create_kpi_card(kpi_frame, 1, "SHA-256 Calculados", "0")
        self.kpi_dups = self._create_kpi_card(kpi_frame, 2, "Duplicatas Achadas", "0")
        self.kpi_saved = self._create_kpi_card(kpi_frame, 3, "Espaço Recuperável", "0 B")

        status_frame = ctk.CTkFrame(self, fg_color="transparent")
        status_frame.pack(fill="x", padx=24, pady=(0, 8))

        self.status_label = ctk.CTkLabel(
            status_frame, text="Pronto. Escolha uma pasta ou clique em ⚡ Pasta Demo.", text_color="#cbd5e1"
        )
        self.status_label.pack(side="left")

        self.progress = ctk.CTkProgressBar(status_frame, width=220)
        self.progress.pack(side="right")
        self.progress.set(0)

        self.log_box = ctk.CTkTextbox(
            self,
            font=ctk.CTkFont(family="Consolas", size=12),
            wrap="none",
        )
        self.log_box.pack(fill="both", expand=True, padx=24, pady=(4, 20))
        self._write_log("Dica: clique em '⚡ Pasta Demo' e depois em '🔍 Simular (Dry-Run)' para testar com segurança.\n")

    def _create_kpi_card(self, parent, col: int, title: str, initial: str) -> ctk.CTkLabel:
        card = ctk.CTkFrame(parent)
        card.grid(row=0, column=col, sticky="nsew", padx=5)

        ctk.CTkLabel(card, text=title, text_color="#94a3b8", font=ctk.CTkFont(size=12)).pack(
            anchor="w", padx=14, pady=(10, 2)
        )
        value_label = ctk.CTkLabel(card, text=initial, font=ctk.CTkFont(size=22, weight="bold"))
        value_label.pack(anchor="w", padx=14, pady=(0, 12))
        return value_label

    def _write_log(self, text: str, clear: bool = False) -> None:
        self.log_box.configure(state="normal")
        if clear:
            self.log_box.delete("1.0", "end")
        self.log_box.insert("end", text)
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _set_busy(self, busy: bool, status_text: str) -> None:
        self.is_busy = busy
        state = "disabled" if busy else "normal"
        for btn in (self.btn_browse, self.btn_demo, self.btn_simulate, self.btn_execute, self.btn_undo):
            btn.configure(state=state)
        self.status_label.configure(text=status_text)

        if busy:
            self.progress.configure(mode="indeterminate")
            self.progress.start()
        else:
            self.progress.stop()
            self.progress.configure(mode="determinate")
            self.progress.set(1)

    def _choose_folder(self) -> None:
        selected = filedialog.askdirectory(title="Selecione a pasta para organizar")
        if selected:
            self.dir_entry.delete(0, "end")
            self.dir_entry.insert(0, selected)
            self.current_plan = None

    def _generate_demo(self) -> None:
        demo_path = create_demo_folder()
        self.dir_entry.delete(0, "end")
        self.dir_entry.insert(0, str(demo_path))
        self.current_plan = None
        self._write_log(
            f"✅ Pasta de demonstração pronta em:\n   {demo_path}\n"
            "   Contém arquivos variados + cópias idênticas com nomes diferentes.\n"
            "   Agora clique em '🔍 Simular (Dry-Run)' para ver o detector SHA-256 em ação!\n",
            clear=True,
        )
        self.status_label.configure(text="Pasta demo criada! Clique em Simular.")

    def _get_valid_target(self) -> Optional[Path]:
        raw = self.dir_entry.get().strip()
        if not raw:
            messagebox.showwarning("Pasta não informada", "Selecione uma pasta ou clique em Pasta Demo.")
            return None
        path = Path(raw)
        if not path.is_dir():
            messagebox.showerror("Pasta inválida", "O caminho informado não existe ou não é uma pasta.")
            return None
        return path

    def _run_simulation(self) -> None:
        target = self._get_valid_target()
        if not target or self.is_busy:
            return

        isolate = self.var_quarantine.get()
        self._set_busy(True, "Analisando arquivos e calculando hashes SHA-256...")

        def worker():
            try:
                plan = build_plan(target, isolate_duplicates=isolate)
                self.ui_queue.put(("simulation_done", plan))
            except Exception as exc:
                self.ui_queue.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _run_execute(self) -> None:
        target = self._get_valid_target()
        if not target or self.is_busy:
            return

        isolate = self.var_quarantine.get()
        confirm = messagebox.askyesno(
            "Confirmar Organização",
            f"Deseja organizar os arquivos em:\n{target}\n\n"
            "Você poderá reverter tudo depois usando 'Desfazer Última'.",
        )
        if not confirm:
            return

        self._set_busy(True, "Movendo arquivos e registrando sessão no SQLite...")

        def worker():
            try:
                plan = build_plan(target, isolate_duplicates=isolate)
                moved_count, errors = execute_plan(plan, self.db)
                self.ui_queue.put(("execute_done", (plan, moved_count, errors)))
            except Exception as exc:
                self.ui_queue.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _run_undo(self) -> None:
        if self.is_busy:
            return

        session = self.db.get_last_active_session()
        if not session:
            messagebox.showinfo("Nada para desfazer", "Não há nenhuma organização ativa no histórico.")
            return

        confirm = messagebox.askyesno(
            "Confirmar Rollback",
            f"Restaurar {session['files_count']} arquivo(s) da sessão de {session['created_at']}?\n"
            f"Pasta: {session['target_dir']}",
        )
        if not confirm:
            return

        self._set_busy(True, "Restaurando arquivos para os locais originais...")

        def worker():
            try:
                restored, errors = undo_last_session(self.db)
                self.ui_queue.put(("undo_done", (restored, errors)))
            except Exception as exc:
                self.ui_queue.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _update_kpis(self, plan: OrganizationPlan) -> None:
        report = plan.scan_report
        self.kpi_scanned.configure(text=str(report.files_scanned))
        self.kpi_hashed.configure(text=str(report.files_hashed))
        self.kpi_dups.configure(text=str(len(report.duplicates_to_quarantine)))
        self.kpi_saved.configure(text=format_bytes(report.bytes_recoverable))

    def _poll_queue(self) -> None:
        try:
            while True:
                event, payload = self.ui_queue.get_nowait()

                if event == "simulation_done":
                    plan: OrganizationPlan = payload
                    self.current_plan = plan
                    self._update_kpis(plan)
                    self._set_busy(False, f"Simulação concluída: {len(plan.moves)} arquivo(s) planejado(s).")

                    lines = ["=== PRÉVIA (DRY-RUN) — NENHUM ARQUIVO FOI MOVIDO ===\n"]
                    lines.append(
                        f"Otimização: de {plan.scan_report.files_scanned} arquivos, apenas "
                        f"{plan.scan_report.files_hashed} precisaram de cálculo SHA-256.\n\n"
                    )
                    if not plan.moves:
                        lines.append("Nenhum arquivo solto encontrado nesta pasta.\n")
                    else:
                        for item in plan.moves:
                            rel_dest = item.destination.relative_to(plan.target_dir)
                            lines.append(f"[{item.reason:<22}] {item.source.name}  -->  {rel_dest}\n")
                    self._write_log("".join(lines), clear=True)

                elif event == "execute_done":
                    plan, moved_count, errors = payload
                    self._update_kpis(plan)
                    self._set_busy(False, f"Concluído! {moved_count} arquivo(s) organizado(s).")

                    lines = [f"✅ ORGANIZAÇÃO CONCLUÍDA ({moved_count} arquivo(s) movido(s))\n\n"]
                    for item in plan.moves:
                        rel_dest = item.destination.relative_to(plan.target_dir)
                        lines.append(f"MOVIDO: {item.source.name}  -->  {rel_dest}\n")
                    if errors:
                        lines.append("\n⚠️ Avisos:\n" + "\n".join(errors) + "\n")
                    lines.append("\nSessão salva no SQLite. Clique em '↩ Desfazer Última' se quiser reverter.\n")
                    self._write_log("".join(lines), clear=True)

                elif event == "undo_done":
                    restored, errors = payload
                    self._set_busy(False, f"Rollback concluído: {restored} arquivo(s) restaurado(s).")
                    lines = [f"↩ ROLLBACK CONCLUÍDO — {restored} arquivo(s) devolvido(s) à origem.\n"]
                    if errors:
                        lines.append("\n⚠️ Avisos:\n" + "\n".join(errors) + "\n")
                    self._write_log("".join(lines), clear=True)

                elif event == "error":
                    self._set_busy(False, "Ocorreu um erro durante a operação.")
                    messagebox.showerror("Erro", payload)

        except queue.Empty:
            pass
        finally:
            self.after(100, self._poll_queue)
