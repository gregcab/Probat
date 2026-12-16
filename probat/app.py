"""Probat main window."""
from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from . import APP_NAME, __version__, capture, macapi, winapi
from .annotator import Annotator
from .hotkeys import HotkeyError, HotkeyManager, format_hotkey, parse_hotkey
from .region_selector import RegionSelector
from .report_docx import STATUS_COLORS, default_report_path, export_docx
from .session import STATUSES, Step, TestSession, status_label
from .settings import Settings

THUMB_H = 44
PREVIEW_W, PREVIEW_H = 380, 240
ACCEL = "Cmd+" if macapi.IS_MAC else "Ctrl+"
META_FIELDS = [
    ("project", "Projet"),
    ("test_case_id", "ID du cas de test"),
    ("test_title", "Titre du test"),
    ("tester", "Testeur"),
    ("environment", "Environnement"),
    ("version", "Version / build"),
]
MODE_LABELS = {"area": "zone", "window": "fenêtre", "screen": "plein écran", "import": "image importée"}
NO_DESCRIPTION = "(sans description)"


def fr_time(ts: str) -> str:
    """'2026-12-16T10:05:00' -> '16/12/2026 10:05:00'."""
    date, _, time = ts.partition("T")
    parts = date.split("-")
    return (f"{parts[2]}/{parts[1]}/{parts[0]} {time}" if len(parts) == 3 else ts).strip()


def open_path(path: Path) -> None:
    try:
        if sys.platform == "win32":
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except OSError:
        pass


class ProbatApp(tk.Tk):
    def __init__(self, settings: Settings | None = None, enable_hotkeys: bool = True):
        super().__init__()
        self.settings = settings or Settings.load()
        self.session = TestSession(tester=self.settings.tester)
        self.hotkeys = HotkeyManager()
        self.events: queue.Queue[str] = queue.Queue()
        self.busy = False
        self.thumbs: dict[str, ImageTk.PhotoImage] = {}
        self.preview_photo = None
        self.current: Step | None = None
        self._save_job = None
        self._loading = False

        self.title(f"{APP_NAME} – capture de preuves de test")
        self.geometry("1100x680")
        self.minsize(900, 560)
        self._style()
        self._build_menu()
        self._build_ui()
        self._load_session_into_form()
        self.protocol("WM_DELETE_WINDOW", self.quit_app)
        self.after(100, self._poll_events)
        if enable_hotkeys:
            self.register_hotkeys(show_errors=True)

    # ===================================================================== UI
    def _style(self):
        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        elif "aqua" in style.theme_names():
            style.theme_use("aqua")
        elif "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Treeview", rowheight=THUMB_H + 6)
        style.configure("Big.TButton", padding=(12, 8), font=("Segoe UI", 10, "bold"))
        style.configure("Accent.TButton", font=("Segoe UI", 9, "bold"))
        style.configure("Hint.TLabel", foreground="#666666")
        style.configure("Result.TLabel", font=("Segoe UI", 11, "bold"), foreground="white", padding=(10, 4))

    def _build_menu(self):
        menubar = tk.Menu(self)
        m_file = tk.Menu(menubar, tearoff=False)
        m_file.add_command(label="Nouvelle session de test", accelerator=f"{ACCEL}N", command=self.new_session)
        m_file.add_command(label="Ouvrir une session de test…", accelerator=f"{ACCEL}O", command=self.open_session)
        m_file.add_command(label="Ouvrir le dossier de la session", command=self.open_folder)
        m_file.add_separator()
        m_file.add_command(label="Exporter vers Word…", accelerator=f"{ACCEL}E", command=self.export_word)
        m_file.add_separator()
        m_file.add_command(label="Paramètres…", command=self.open_settings)
        m_file.add_separator()
        m_file.add_command(label="Quitter", command=self.quit_app)
        menubar.add_cascade(label="Fichier", menu=m_file)
        m_cap = tk.Menu(menubar, tearoff=False)
        m_cap.add_command(label="Capturer une zone", command=lambda: self.capture("area", True))
        m_cap.add_command(label="Capturer la fenêtre active", command=lambda: self.capture("window", True))
        m_cap.add_command(label="Capturer le plein écran", command=lambda: self.capture("screen", True))
        m_cap.add_command(label="Importer une image…", command=self.import_image)
        menubar.add_cascade(label="Capture", menu=m_cap)
        m_help = tk.Menu(menubar, tearoff=False)
        m_help.add_command(label="Mode d'emploi", command=self.show_help)
        m_help.add_command(label="À propos", command=lambda: messagebox.showinfo(
            "À propos", f"{APP_NAME} {__version__}\nCapture de preuves de test pour les testeurs IT.",
            parent=self))
        menubar.add_cascade(label="Aide", menu=m_help)
        self.config(menu=menubar)
        for mod in ("Control", "Command") if macapi.IS_MAC else ("Control",):
            self.bind_all(f"<{mod}-n>", lambda e: self.new_session())
            self.bind_all(f"<{mod}-o>", lambda e: self.open_session())
            self.bind_all(f"<{mod}-e>", lambda e: self.export_word())

    def _build_ui(self):
        # ---- capture toolbar
        top = ttk.Frame(self, padding=(8, 8, 8, 4))
        top.pack(fill=tk.X)
        self.btn_area = ttk.Button(top, style="Big.TButton", command=lambda: self.capture("area", True))
        self.btn_area.pack(side=tk.LEFT, padx=(0, 6))
        self.btn_window = ttk.Button(top, style="Big.TButton", command=lambda: self.capture("window", True))
        self.btn_window.pack(side=tk.LEFT, padx=6)
        self.btn_screen = ttk.Button(top, style="Big.TButton", command=lambda: self.capture("screen", True))
        self.btn_screen.pack(side=tk.LEFT, padx=6)
        ttk.Button(top, text="📄 Exporter vers Word", style="Big.TButton",
                   command=self.export_word).pack(side=tk.RIGHT)
        self.result_label = ttk.Label(top, text="", style="Result.TLabel")
        self.result_label.pack(side=tk.RIGHT, padx=10)
        self._refresh_button_labels()

        self.annotate_var = tk.BooleanVar(value=self.settings.annotate_after_capture)
        opts = ttk.Frame(self, padding=(8, 0, 8, 6))
        opts.pack(fill=tk.X)
        ttk.Checkbutton(opts, text="Ouvrir l'éditeur après chaque capture (annoter / flouter)",
                        variable=self.annotate_var, command=self._toggle_annotate).pack(side=tk.LEFT)
        ttk.Label(opts, style="Hint.TLabel",
                  text="Astuce : utilisez les raccourcis pendant le test – Probat reste en arrière-plan."
                  ).pack(side=tk.LEFT, padx=16)

        body = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        body.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 4))

        # ---- test information
        meta = ttk.LabelFrame(body, text="Informations du test", padding=8)
        self.meta_vars: dict[str, tk.StringVar] = {}
        for row, (key, label) in enumerate(META_FIELDS):
            ttk.Label(meta, text=label).grid(row=row, column=0, sticky=tk.W, pady=2)
            var = tk.StringVar()
            var.trace_add("write", lambda *_a, k=key: self._meta_changed(k))
            ttk.Entry(meta, textvariable=var, width=24).grid(row=row, column=1, sticky=tk.EW, pady=2)
            self.meta_vars[key] = var
        ttk.Label(meta, text="Description / objectif").grid(row=len(META_FIELDS), column=0,
                                                             columnspan=2, sticky=tk.W, pady=(8, 2))
        self.desc_text = tk.Text(meta, width=26, height=8, wrap=tk.WORD, font=("Segoe UI", 9))
        self.desc_text.grid(row=len(META_FIELDS) + 1, column=0, columnspan=2, sticky=tk.NSEW)
        self.desc_text.bind("<KeyRelease>", lambda e: self._meta_changed("description"))
        self.folder_label = ttk.Label(meta, style="Hint.TLabel", wraplength=260, text="")
        self.folder_label.grid(row=len(META_FIELDS) + 2, column=0, columnspan=2, sticky=tk.W, pady=(8, 0))
        meta.columnconfigure(1, weight=1)
        meta.rowconfigure(len(META_FIELDS) + 1, weight=1)
        body.add(meta, weight=0)

        # ---- step list
        steps = ttk.LabelFrame(body, text="Étapes", padding=6)
        cols = ("n", "caption", "status", "time")
        self.tree = ttk.Treeview(steps, columns=cols, show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="Capture")
        self.tree.configure(displaycolumns=("n", "caption", "status", "time"))
        self.tree.column("#0", width=96, minwidth=80, stretch=False)
        for col, text, width, stretch in (("n", "N°", 30, False), ("caption", "Étape", 130, True),
                                          ("status", "Statut", 66, False), ("time", "Heure", 62, False)):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, stretch=stretch, anchor=tk.W if col == "caption" else tk.CENTER)
        for status, color in STATUS_COLORS.items():
            self.tree.tag_configure(status, foreground="#" + color)
        scroll = ttk.Scrollbar(steps, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.grid(row=0, column=0, sticky=tk.NSEW)
        scroll.grid(row=0, column=1, sticky=tk.NS)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._select_from_tree())
        self.tree.bind("<Double-1>", lambda e: self.annotate_current())
        self.tree.bind("<Delete>", lambda e: self.delete_current())
        btns = ttk.Frame(steps)
        btns.grid(row=1, column=0, columnspan=2, sticky=tk.EW, pady=(6, 0))
        ttk.Button(btns, text="▲", width=3, command=lambda: self.move_current(-1)).pack(side=tk.LEFT)
        ttk.Button(btns, text="▼", width=3, command=lambda: self.move_current(1)).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="✎ Annoter / flouter", command=self.annotate_current).pack(side=tk.LEFT, padx=4)
        ttk.Button(btns, text="🗑 Supprimer", command=self.delete_current).pack(side=tk.LEFT, padx=4)
        steps.rowconfigure(0, weight=1)
        steps.columnconfigure(0, weight=1)
        body.add(steps, weight=1)

        # ---- step details
        detail = ttk.LabelFrame(body, text="Étape sélectionnée", padding=8)
        self.preview = ttk.Label(detail, anchor=tk.CENTER, text="Aucune étape sélectionnée",
                                 style="Hint.TLabel", cursor="hand2")
        self.preview.pack(fill=tk.X)
        self.preview.bind("<Double-1>", lambda e: self.annotate_current())
        self.window_label = ttk.Label(detail, style="Hint.TLabel", wraplength=PREVIEW_W)
        self.window_label.pack(fill=tk.X, pady=(4, 6))
        ttk.Label(detail, text="Description de l'étape").pack(anchor=tk.W)
        self.caption_var = tk.StringVar()
        self.caption_var.trace_add("write", lambda *_: self._detail_changed())
        self.caption_entry = ttk.Entry(detail, textvariable=self.caption_var)
        self.caption_entry.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(detail, text="Statut").pack(anchor=tk.W)
        self.status_var = tk.StringVar(value="Info")
        srow = ttk.Frame(detail)
        srow.pack(fill=tk.X, pady=(0, 6))
        for s in STATUSES:
            ttk.Radiobutton(srow, text=status_label(s), value=s, variable=self.status_var,
                            command=self._detail_changed).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Label(detail, text="Commentaire (résultat attendu / obtenu)").pack(anchor=tk.W)
        self.comment_text = tk.Text(detail, width=48, height=6, wrap=tk.WORD, font=("Segoe UI", 9))
        self.comment_text.pack(fill=tk.BOTH, expand=True)
        self.comment_text.bind("<KeyRelease>", lambda e: self._detail_changed())
        body.add(detail, weight=0)
        self._set_detail_state(False)

        # ---- status bar
        self.status = ttk.Label(self, anchor=tk.W, padding=(8, 3), relief=tk.SUNKEN)
        self.status.pack(fill=tk.X, side=tk.BOTTOM)
        self.set_status("Prêt. Remplissez les informations du test, puis capturez vos étapes.")

    def _refresh_button_labels(self):
        s = self.settings
        self.btn_area.configure(text=f"⬚ Capturer une zone\n{format_hotkey(s.hotkey_area)}")
        self.btn_window.configure(text=f"🗔 Fenêtre active\n{format_hotkey(s.hotkey_window)}")
        self.btn_screen.configure(text=f"🖵 Plein écran\n{format_hotkey(s.hotkey_screen)}")

    def set_status(self, text: str):
        self.status.configure(text=text)

    def _toggle_annotate(self):
        self.settings.annotate_after_capture = self.annotate_var.get()
        self.settings.save()

    # ================================================================ hotkeys
    def register_hotkeys(self, show_errors: bool = False) -> list[str]:
        s = self.settings
        errors = self.hotkeys.start({
            s.hotkey_area: lambda: self.events.put("area"),
            s.hotkey_window: lambda: self.events.put("window"),
            s.hotkey_screen: lambda: self.events.put("screen"),
        })
        if errors and show_errors and winapi.IS_WINDOWS:
            messagebox.showwarning("Raccourcis", "Certains raccourcis n'ont pas pu être activés :\n\n"
                                   + "\n".join(errors) + "\n\nChangez-les dans Fichier › Paramètres.",
                                   parent=self)
        return errors

    def _poll_events(self):
        try:
            while True:
                mode = self.events.get_nowait()
                self.capture(mode, from_button=False)
        except queue.Empty:
            pass
        self.after(100, self._poll_events)

    # ================================================================ capture
    def _app_has_focus(self) -> bool:
        try:
            return self.focus_displayof() is not None
        except (KeyError, tk.TclError):
            return False

    def capture(self, mode: str, from_button: bool):
        if self.busy:
            return
        if macapi.IS_MAC and not macapi.has_screen_access():
            self._ask_screen_permission()
            return
        self.busy = True
        self._close_toast()  # never let the confirmation appear in the next capture
        # Hide Probat only when it could appear in the screenshot.
        hide = from_button or (self._app_has_focus() and self.state() == "normal")
        self._was_visible = self.state() == "normal"
        if hide:
            self.withdraw()
        if from_button and mode != "area":
            delay = max(0, int(self.settings.button_delay))
            self.set_status(f"Capture dans {delay} s – cliquez sur la fenêtre à capturer…")
            wait = delay * 1000 + 50
        else:
            wait = 250 if hide else 30  # let the window disappear from the screen
        self.after(wait, lambda: self._do_capture(mode, hide))

    def _ask_screen_permission(self):  # pragma: no cover - macOS only
        macapi.request_screen_access()
        if messagebox.askyesno(
                "Autorisation nécessaire",
                "Pour faire des captures, macOS doit autoriser Probat à enregistrer l'écran.\n\n"
                "Dans Réglages Système › Confidentialité et sécurité › Enregistrement de l'écran "
                "(ou « Enregistrement de l'écran et de l'audio système »), activez Probat, "
                "puis quittez et relancez Probat.\n\n"
                "Ouvrir ces réglages maintenant ?", parent=self):
            macapi.open_screen_recording_settings()

    def _do_capture_mac(self, mode: str, hidden: bool):  # pragma: no cover - macOS only
        """screencapture blocks (area selection waits for the user): run it off the Tk thread."""
        result: dict = {}

        def work():
            try:
                if mode == "area":
                    result["cap"] = capture.capture_area_native()
                elif mode == "window":
                    result["cap"] = capture.capture_active_window()
                else:
                    result["cap"] = capture.capture_screen()
            except Exception as exc:
                result["error"] = exc

        thread = threading.Thread(target=work, daemon=True, name="capture")
        thread.start()

        def poll():
            if thread.is_alive():
                self.after(80, poll)
                return
            cap = result.get("cap")
            if cap is None:
                self._after_capture(None, mode, "", hidden)
                if "error" in result:
                    messagebox.showerror("Échec de la capture", str(result["error"]), parent=self)
                return
            self._after_capture(cap.image, cap.mode, cap.window_title, hidden)

        self.after(80, poll)

    def _do_capture(self, mode: str, hidden: bool):
        if macapi.IS_MAC:  # pragma: no cover
            self._do_capture_mac(mode, hidden)
            return
        try:
            if mode == "area":
                title = capture.active_window_title(exclude=APP_NAME)
                desktop, origin = capture.grab_desktop()
                RegionSelector(self, desktop, origin,
                               lambda img: self._after_capture(img, "area", title, hidden))
                return
            cap = capture.capture_active_window() if mode == "window" else capture.capture_screen()
            self._after_capture(cap.image, cap.mode, cap.window_title, hidden)
        except Exception as exc:  # pragma: no cover - depends on the desktop
            self._after_capture(None, mode, "", hidden)
            messagebox.showerror("Échec de la capture", str(exc), parent=self)

    def _after_capture(self, image: Image.Image | None, mode: str, title: str, hidden: bool):
        if hidden and self._was_visible:
            self.deiconify()
        self.busy = False
        if image is None:
            self.set_status("Capture annulée.")
            return
        self.add_image(image, mode, title)

    def add_image(self, image: Image.Image, mode: str = "area", title: str = ""):
        self._flush_pending()
        step = self.session.add_capture(image, self.settings.output_dir, mode=mode, window_title=title)
        self._refresh_tree(select=step.id)
        self.set_status(f"Étape {len(self.session.steps)} capturée ({image.width}×{image.height}) "
                        f"→ {self.session.image_path(step)}")
        self._toast(f"✔ Étape {len(self.session.steps)} capturée")
        if self.annotate_var.get():
            self.annotate_current()

    def import_image(self):
        path = filedialog.askopenfilename(parent=self, title="Importer une image",
                                          filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.gif"),
                                                     ("Tous les fichiers", "*.*")])
        if path:
            with Image.open(path) as img:
                self.add_image(img.convert("RGB"), "import", Path(path).name)

    def _close_toast(self):
        t, self._toast_win = getattr(self, "_toast_win", None), None
        if t is not None:
            try:
                t.destroy()
            except tk.TclError:
                pass

    def _toast(self, text: str):
        """Small non-focus-stealing confirmation in the bottom-right corner."""
        self._close_toast()
        try:
            t = self._toast_win = tk.Toplevel(self)
            t.overrideredirect(True)
            t.attributes("-topmost", True)
            try:
                t.attributes("-alpha", 0.92)
            except tk.TclError:
                pass
            tk.Label(t, text=text, bg="#2e7d32", fg="white", font=("Segoe UI", 11, "bold"),
                     padx=16, pady=10).pack()
            t.update_idletasks()
            x = self.winfo_screenwidth() - t.winfo_width() - 24
            y = self.winfo_screenheight() - t.winfo_height() - 64
            t.geometry(f"+{x}+{y}")
            t.after(1400, lambda: t is self._toast_win and self._close_toast())
        except tk.TclError:
            pass

    # ================================================================ steps
    def _thumb(self, step: Step):
        if step.id not in self.thumbs:
            try:
                with Image.open(self.session.image_path(step)) as im:
                    im = im.convert("RGB")
                    im.thumbnail((100, THUMB_H))
                    self.thumbs[step.id] = ImageTk.PhotoImage(im)
            except OSError:
                return ""
        return self.thumbs[step.id]

    def _refresh_tree(self, select: str | None = None):
        self.tree.delete(*self.tree.get_children())
        for i, step in enumerate(self.session.steps, start=1):
            self.tree.insert("", tk.END, iid=step.id, image=self._thumb(step), tags=(step.status,),
                             values=(i, step.caption or step.window_title or NO_DESCRIPTION,
                                     status_label(step.status), step.timestamp[11:19]))
        if select and self.tree.exists(select):
            self.tree.selection_set(select)
            self.tree.see(select)
        elif not self.session.steps:
            self._show_step(None)
        self._refresh_result()

    def _refresh_result(self):
        status = self.session.overall_status
        color = "#" + STATUS_COLORS.get(status, "616161")
        ttk.Style(self).configure("Result.TLabel", background=color)
        self.result_label.configure(text=f"Résultat : {status_label(status)}  ({len(self.session.steps)} étapes)")
        self.folder_label.configure(text=f"Enregistré dans : {self.session.folder}" if self.session.folder
                                    else f"Sera enregistré dans : {self.settings.output_dir}")
        name = self.session.test_case_id or self.session.test_title
        self.title(f"{APP_NAME} – {name}" if name else f"{APP_NAME} – capture de preuves de test")

    def _select_from_tree(self):
        self._flush_pending()
        sel = self.tree.selection()
        step = next((s for s in self.session.steps if sel and s.id == sel[0]), None)
        self._show_step(step)

    def _set_detail_state(self, enabled: bool):
        state = tk.NORMAL if enabled else tk.DISABLED
        self.caption_entry.configure(state=state)
        self.comment_text.configure(state=state)

    def _show_step(self, step: Step | None):
        self._loading = True
        self.current = step
        self._set_detail_state(True)
        self.comment_text.delete("1.0", tk.END)
        if step is None:
            self.preview.configure(image="", text="Aucune étape sélectionnée")
            self.preview_photo = None
            self.caption_var.set("")
            self.window_label.configure(text="")
            self._set_detail_state(False)
            self._loading = False
            return
        try:
            with Image.open(self.session.image_path(step)) as im:
                im = im.convert("RGB")
                size = im.size
                im.thumbnail((PREVIEW_W, PREVIEW_H))
                self.preview_photo = ImageTk.PhotoImage(im)
            self.preview.configure(image=self.preview_photo, text="")
        except OSError:
            size = (0, 0)
            self.preview.configure(image="", text="Image introuvable")
        self.window_label.configure(
            text=f"{fr_time(step.timestamp)} · {size[0]}×{size[1]} · {MODE_LABELS.get(step.mode, step.mode)}"
                 + (f"\nFenêtre : {step.window_title}" if step.window_title else "")
                 + "\nDouble-cliquez sur l'image pour annoter / flouter.")
        self.caption_var.set(step.caption)
        self.status_var.set(step.status)
        self.comment_text.insert("1.0", step.comment)
        self._loading = False

    def _detail_changed(self):
        if self._loading or self.current is None:
            return
        step = self.current
        step.caption = self.caption_var.get()
        step.status = self.status_var.get()
        step.comment = self.comment_text.get("1.0", "end-1c")
        if self.tree.exists(step.id):
            n = self.session.steps.index(step) + 1
            self.tree.item(step.id, tags=(step.status,),
                           values=(n, step.caption or step.window_title or NO_DESCRIPTION,
                                   status_label(step.status), step.timestamp[11:19]))
        self._refresh_result()
        self._schedule_save()

    def _schedule_save(self):
        if self._save_job:
            self.after_cancel(self._save_job)
        self._save_job = self.after(600, self._flush_pending)

    def _flush_pending(self):
        if self._save_job:
            self.after_cancel(self._save_job)
            self._save_job = None
        self.session.save()

    def move_current(self, delta: int):
        if self.current:
            self.session.move_step(self.current, delta)
            self._refresh_tree(select=self.current.id)

    def delete_current(self):
        step = self.current
        if not step:
            return
        n = self.session.steps.index(step) + 1
        if messagebox.askyesno("Supprimer l'étape", f"Supprimer l'étape {n} et son image ?", parent=self):
            self.session.remove_step(step)
            self.thumbs.pop(step.id, None)
            self.current = None
            self._refresh_tree()

    def annotate_current(self):
        step = self.current
        if not step:
            return
        try:
            with Image.open(self.session.image_path(step)) as im:
                img = im.convert("RGB")
        except OSError as exc:
            messagebox.showerror("Annoter", str(exc), parent=self)
            return

        def saved(new_img):
            self.session.replace_image(step, new_img, keep_original=self.settings.keep_original)
            self.thumbs.pop(step.id, None)
            self._refresh_tree(select=step.id)
            self._show_step(step)
            self.set_status("Annotations enregistrées.")

        n = self.session.steps.index(step) + 1
        Annotator(self, img, saved, title=f"Étape {n}")

    # ================================================================ session
    def _meta_changed(self, key: str):
        if self._loading:
            return
        if key == "description":
            self.session.description = self.desc_text.get("1.0", "end-1c")
        else:
            setattr(self.session, key, self.meta_vars[key].get())
        if key == "tester" and self.session.tester != self.settings.tester:
            self.settings.tester = self.session.tester
            self.settings.save()
        self._refresh_result()
        self._schedule_save()

    def _load_session_into_form(self):
        self._loading = True
        for key, var in self.meta_vars.items():
            var.set(getattr(self.session, key))
        self.desc_text.delete("1.0", tk.END)
        self.desc_text.insert("1.0", self.session.description)
        self._loading = False
        self.thumbs.clear()
        self.current = None
        self._refresh_tree(select=self.session.steps[0].id if self.session.steps else None)

    def new_session(self):
        self._flush_pending()
        if self.session.steps and not messagebox.askyesno(
                "Nouvelle session de test",
                "Commencer une nouvelle session de test ?\n"
                "La session actuelle est enregistrée et pourra être rouverte.",
                parent=self):
            return
        self.session = TestSession(tester=self.settings.tester, project=self.session.project,
                                   environment=self.session.environment, version=self.session.version)
        self._load_session_into_form()
        self.set_status("Nouvelle session de test.")

    def open_session(self):
        path = filedialog.askopenfilename(parent=self, title="Ouvrir une session de test",
                                          initialdir=self.settings.output_dir,
                                          filetypes=[("Session Probat", "session.json")])
        if not path:
            return
        self._flush_pending()
        try:
            self.session = TestSession.load(path)
        except (OSError, ValueError, TypeError) as exc:
            messagebox.showerror("Ouvrir une session", f"Impossible d'ouvrir cette session :\n{exc}", parent=self)
            return
        self._load_session_into_form()
        self.set_status(f"Session ouverte : {self.session.folder}")

    def open_folder(self):
        folder = self.session.folder or Path(self.settings.output_dir)
        folder.mkdir(parents=True, exist_ok=True)
        open_path(folder)

    def export_word(self):
        self._flush_pending()
        if not self.session.steps:
            messagebox.showinfo("Export", "Capturez d'abord au moins une étape.", parent=self)
            return
        initial = default_report_path(self.session)
        path = filedialog.asksaveasfilename(parent=self, title="Exporter la preuve de test vers Word",
                                            initialdir=str(initial.parent), initialfile=initial.name,
                                            defaultextension=".docx",
                                            filetypes=[("Document Word", "*.docx")])
        if not path:
            return
        try:
            out = export_docx(self.session, path)
        except PermissionError:
            messagebox.showerror("Export", "Impossible d'écrire le fichier – est-il ouvert dans Word ?", parent=self)
            return
        self.set_status(f"Exporté → {out}")
        if self.settings.open_report_after_export:
            open_path(out)

    # ================================================================ settings
    def open_settings(self):
        SettingsDialog(self)

    def show_help(self):
        s = self.settings
        messagebox.showinfo("Mode d'emploi de Probat", (
            "1. Remplissez les informations du test (cas de test, environnement…).\n"
            "2. Faites votre test. À chaque étape, appuyez sur un raccourci :\n"
            f"     {format_hotkey(s.hotkey_area)}  – sélectionner une zone\n"
            f"     {format_hotkey(s.hotkey_window)}  – capturer la fenêtre active\n"
            f"     {format_hotkey(s.hotkey_screen)}  – capturer le plein écran\n"
            "   (ou utilisez les boutons : Probat se cache et attend "
            f"{s.button_delay} s pour que vous cliquiez sur la fenêtre à capturer).\n"
            "3. Pour chaque étape, indiquez la description, le statut "
            "(Réussi / Échec / Bloqué / Info) et un commentaire si besoin.\n"
            "4. Double-cliquez sur une capture pour l'annoter : cadres, flèches, texte, "
            "surlignage, flou ou masque sur les données sensibles, rognage.\n"
            "5. Fichier › Exporter vers Word crée le document de preuve de test.\n\n"
            "Tout est enregistré automatiquement dans le dossier de la session."), parent=self)

    def quit_app(self):
        self._flush_pending()
        self.hotkeys.stop()
        self.destroy()


class SettingsDialog(tk.Toplevel):
    def __init__(self, app: ProbatApp):
        super().__init__(app)
        self.app = app
        s = app.settings
        self.title("Probat – Paramètres")
        self.resizable(False, False)
        self.transient(app)
        frm = ttk.Frame(self, padding=12)
        frm.pack(fill=tk.BOTH, expand=True)
        self.vars = {
            "tester": tk.StringVar(value=s.tester),
            "output_dir": tk.StringVar(value=s.output_dir),
            "hotkey_area": tk.StringVar(value=s.hotkey_area),
            "hotkey_window": tk.StringVar(value=s.hotkey_window),
            "hotkey_screen": tk.StringVar(value=s.hotkey_screen),
            "button_delay": tk.IntVar(value=s.button_delay),
            "keep_original": tk.BooleanVar(value=s.keep_original),
            "open_report_after_export": tk.BooleanVar(value=s.open_report_after_export),
        }
        rows = [
            ("Nom du testeur par défaut", "tester"),
            ("Dossier d'enregistrement", "output_dir"),
            ("Raccourci – zone", "hotkey_area"),
            ("Raccourci – fenêtre active", "hotkey_window"),
            ("Raccourci – plein écran", "hotkey_screen"),
        ]
        for r, (label, key) in enumerate(rows):
            ttk.Label(frm, text=label).grid(row=r, column=0, sticky=tk.W, pady=3)
            ttk.Entry(frm, textvariable=self.vars[key], width=42).grid(row=r, column=1, sticky=tk.EW, pady=3)
        ttk.Button(frm, text="…", width=3, command=self._browse).grid(row=1, column=2, padx=(4, 0))
        r = len(rows)
        ttk.Label(frm, text="Délai des boutons de capture (s)").grid(row=r, column=0, sticky=tk.W, pady=3)
        ttk.Spinbox(frm, from_=0, to=10, textvariable=self.vars["button_delay"], width=5).grid(
            row=r, column=1, sticky=tk.W)
        ttk.Checkbutton(frm, text="Garder une copie non annotée des captures modifiées "
                                  "(décoché = les données floutées ne sont pas conservées)",
                        variable=self.vars["keep_original"]).grid(row=r + 1, column=0, columnspan=3,
                                                                  sticky=tk.W, pady=(8, 2))
        ttk.Checkbutton(frm, text="Ouvrir le document Word après l'export",
                        variable=self.vars["open_report_after_export"]).grid(row=r + 2, column=0,
                                                                             columnspan=3, sticky=tk.W)
        ttk.Label(frm, style="Hint.TLabel",
                  text=("Exemples de raccourcis : Ctrl+Option+A, Cmd+Maj+F9, Ctrl+Option+Cmd+P" if macapi.IS_MAC
                        else "Exemples de raccourcis : Ctrl+Maj+A, Alt+F9, Ctrl+Alt+Impr")
                  ).grid(row=r + 3, column=0, columnspan=3, sticky=tk.W, pady=(8, 0))
        bar = ttk.Frame(frm)
        bar.grid(row=r + 4, column=0, columnspan=3, sticky=tk.E, pady=(12, 0))
        ttk.Button(bar, text="Annuler", command=self.destroy).pack(side=tk.RIGHT)
        ttk.Button(bar, text="Enregistrer", command=self._save).pack(side=tk.RIGHT, padx=6)
        self.after(50, self._grab)

    def _grab(self):
        try:
            self.grab_set()
        except tk.TclError:
            pass

    def _browse(self):
        d = filedialog.askdirectory(parent=self, initialdir=self.vars["output_dir"].get())
        if d:
            self.vars["output_dir"].set(d)

    def _save(self):
        keys = [self.vars[k].get().strip() for k in ("hotkey_area", "hotkey_window", "hotkey_screen")]
        try:
            parsed = [parse_hotkey(k) for k in keys]
        except HotkeyError as exc:
            messagebox.showerror("Paramètres", str(exc), parent=self)
            return
        if len(set(parsed)) != len(parsed):
            messagebox.showerror("Paramètres", "Les trois raccourcis doivent être différents.", parent=self)
            return
        try:
            delay = int(self.vars["button_delay"].get())
        except (tk.TclError, ValueError):
            delay = 2
        s = self.app.settings
        s.tester = self.vars["tester"].get().strip()
        s.output_dir = self.vars["output_dir"].get().strip() or s.output_dir
        s.hotkey_area, s.hotkey_window, s.hotkey_screen = keys
        s.button_delay = max(0, min(10, delay))
        s.keep_original = self.vars["keep_original"].get()
        s.open_report_after_export = self.vars["open_report_after_export"].get()
        s.save()
        self.destroy()
        self.app._refresh_button_labels()
        self.app._refresh_result()
        self.app.register_hotkeys(show_errors=True)


def main():
    winapi.set_dpi_aware()
    app = ProbatApp()
    if len(sys.argv) > 1 and Path(sys.argv[1]).exists():
        try:
            app.session = TestSession.load(sys.argv[1])
            app._load_session_into_form()
        except (OSError, ValueError):
            pass
    app.mainloop()


if __name__ == "__main__":
    main()
