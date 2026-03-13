import os
import re
import json
import shutil
import threading
import sys
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, scrolledtext
from tkinter import ttk


def resource_path(relative_path: str) -> str:
    try:
        base_path = sys._MEIPASS  # type: ignore[attr-defined]
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


def set_windows_app_id():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "hwidfilter.antipublic.app.1"
            )
        except Exception:
            pass


if sys.platform == "win32":
    try:
        import ctypes
        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 0)
    except Exception:
        pass


class HWIDFilterApp:
    def __init__(self, root: tk.Tk):
        self.root = root

        self.root.title("LAP - Logs Anti Public")
        self.root.geometry("1x1+0+0")
        self.root.overrideredirect(False)
        self.root.withdraw()

        self.window_width = 1000
        self.window_height = 720
        self.min_width = 860
        self.min_height = 620

        self.is_maximized = False
        self.previous_geometry = None
        self.drag_start_x = 0
        self.drag_start_y = 0
        self._restoring_from_taskbar = False
        self._title_icon_ref = None
        self._icon_png_ref = None

        # Пути
        self.db_file = tk.StringVar()
        self.source_folder = tk.StringVar()
        self.dest_folder = tk.StringVar()

        # Режимы
        self.mode_var = tk.StringVar(value="all")

        # Управление процессом
        self.stop_process = False
        self.process_thread = None
        self.is_processing = False

        # Статистика
        self.total_hwid_found = 0
        self.total_ip_found = 0
        self.total_moved = 0
        self.missing_file_count = 0
        self.duplicate_count = 0
        self.no_identifier_count = 0
        self.error_count = 0
        self.processed_count = 0

        # Debug лог
        self.debug_log = []

        # Цвета
        self.colors = {
            "bg": "#1e1f22",
            "panel": "#25262b",
            "panel2": "#2b2d31",
            "entry": "#2f3136",
            "text": "#f2f2f2",
            "muted": "#b8bcc8",
            "accent": "#4fa3ff",
            "green": "#39d98a",
            "red": "#ff5c5c",
            "yellow": "#ffcc66",
            "purple": "#b084ff",
            "orange": "#ff9b6a",
            "border": "#3a3d44",
            "log_bg": "#18191c",
            "log_fg": "#e6e6e6",
            "status_bg": "#17181b",
            "title_bg": "#18191c",
            "title_btn_hover": "#31343a",
            "close_hover": "#d84f4f",
        }

        self.setup_root_window()
        self.setup_styles()
        self.create_custom_window()
        self.setup_ui()

        self.root.deiconify()
        self.custom_window.deiconify()
        self.custom_window.lift()
        self.custom_window.focus_force()

        self.root.bind("<Map>", self.on_root_map)
        self.root.bind("<Unmap>", self.on_root_unmap)
        self.root.protocol("WM_DELETE_WINDOW", self.close_all)


    def setup_root_window(self):
        self.set_root_icons()

        self.root.geometry("200x200+-10000+-10000")
        self.root.attributes("-alpha", 0.0)

    def set_root_icons(self):
        ico_path = resource_path("icon.ico")
        png_path = resource_path("icon.png")

        try:
            self.root.iconbitmap(ico_path)
        except Exception:
            pass

        try:
            png_icon = tk.PhotoImage(file=png_path)
            self.root.iconphoto(True, png_icon)
            self._icon_png_ref = png_icon
        except Exception:
            pass

        try:
            title_icon = tk.PhotoImage(file=png_path)
            self._title_icon_ref = title_icon
        except Exception:
            self._title_icon_ref = None


    def create_custom_window(self):
        self.custom_window = tk.Toplevel(self.root)
        self.custom_window.withdraw()
        self.custom_window.title("LAP - Logs Anti Public")
        self.custom_window.overrideredirect(True)
        self.custom_window.configure(bg=self.colors["bg"])
        self.custom_window.minsize(self.min_width, self.min_height)

        screen_w = self.custom_window.winfo_screenwidth()
        screen_h = self.custom_window.winfo_screenheight()
        x = max((screen_w - self.window_width) // 2, 0)
        y = max((screen_h - self.window_height) // 2, 0)
        self.custom_window.geometry(f"{self.window_width}x{self.window_height}+{x}+{y}")

        self.custom_window.protocol("WM_DELETE_WINDOW", self.close_all)

    def minimize_window(self):
        try:
            self.custom_window.withdraw()
            self.root.iconify()
        except Exception:
            pass

    def on_root_unmap(self, event=None):
        try:
            if self.root.state() == "iconic":
                self.custom_window.withdraw()
        except Exception:
            pass

    def on_root_map(self, event=None):
        try:
            if self._restoring_from_taskbar:
                return
            self._restoring_from_taskbar = True

            self.root.after(50, self._restore_custom_window)
        except Exception:
            self._restoring_from_taskbar = False

    def _restore_custom_window(self):
        try:
            self.custom_window.deiconify()
            self.custom_window.overrideredirect(True)
            self.custom_window.lift()
            self.custom_window.focus_force()
        finally:
            self._restoring_from_taskbar = False

    def close_all(self):
        try:
            self.root.destroy()
        except Exception:
            try:
                self.custom_window.destroy()
            except Exception:
                pass

    def toggle_maximize(self, event=None):
        if not self.is_maximized:
            self.previous_geometry = self.custom_window.geometry()
            screen_w = self.custom_window.winfo_screenwidth()
            screen_h = self.custom_window.winfo_screenheight()
            self.custom_window.geometry(f"{screen_w}x{screen_h}+0+0")
            self.is_maximized = True
            self.max_btn.config(text="❐")
        else:
            if self.previous_geometry:
                self.custom_window.geometry(self.previous_geometry)
            self.is_maximized = False
            self.max_btn.config(text="□")

        self.update_log_visibility()

    def start_move(self, event):
        if self.is_maximized:
            return
        self.drag_start_x = event.x_root
        self.drag_start_y = event.y_root

    def do_move(self, event):
        if self.is_maximized:
            return

        delta_x = event.x_root - self.drag_start_x
        delta_y = event.y_root - self.drag_start_y

        x = self.custom_window.winfo_x() + delta_x
        y = self.custom_window.winfo_y() + delta_y

        self.custom_window.geometry(f"+{x}+{y}")

        self.drag_start_x = event.x_root
        self.drag_start_y = event.y_root

    # =========================
    # ttk стили
    # =========================
    def setup_styles(self):
        style = ttk.Style()

        try:
            style.theme_use("clam")
        except Exception:
            pass

        style.configure(
            ".",
            background=self.colors["bg"],
            foreground=self.colors["text"],
            fieldbackground=self.colors["entry"],
            bordercolor=self.colors["border"],
            lightcolor=self.colors["border"],
            darkcolor=self.colors["border"],
            font=("Segoe UI", 9),
            relief="flat"
        )

        style.configure("TFrame", background=self.colors["bg"])
        style.configure("Card.TFrame", background=self.colors["panel"])

        style.configure(
            "TLabelframe",
            background=self.colors["bg"],
            foreground=self.colors["text"],
            borderwidth=1,
            relief="solid"
        )
        style.configure(
            "TLabelframe.Label",
            background=self.colors["bg"],
            foreground=self.colors["text"],
            font=("Segoe UI", 9, "bold")
        )

        style.configure(
            "TLabel",
            background=self.colors["bg"],
            foreground=self.colors["text"],
            font=("Segoe UI", 9)
        )

        style.configure(
            "TEntry",
            fieldbackground=self.colors["entry"],
            foreground=self.colors["text"],
            insertcolor=self.colors["text"],
            borderwidth=1,
            padding=6
        )

        style.map(
            "TEntry",
            fieldbackground=[("readonly", self.colors["entry"])],
            foreground=[("readonly", self.colors["text"])]
        )

        style.configure(
            "TButton",
            background=self.colors["panel2"],
            foreground=self.colors["text"],
            padding=(10, 6),
            borderwidth=1
        )
        style.map(
            "TButton",
            background=[("active", "#353841"), ("disabled", "#2a2c31")],
            foreground=[("disabled", "#7d828f")]
        )

        style.configure(
            "Start.TButton",
            background="#1f7a4d",
            foreground="white",
            font=("Segoe UI", 9, "bold"),
            padding=(12, 8)
        )
        style.map(
            "Start.TButton",
            background=[("active", "#25945e"), ("disabled", "#345744")]
        )

        style.configure(
            "Stop.TButton",
            background="#8c4646",
            foreground="white",
            font=("Segoe UI", 9, "bold"),
            padding=(12, 8)
        )
        style.map(
            "Stop.TButton",
            background=[("active", "#aa5555"), ("disabled", "#5c3b3b")]
        )

        style.configure(
            "Accent.TButton",
            background="#86641f",
            foreground="white",
            font=("Segoe UI", 9, "bold"),
            padding=(12, 8)
        )
        style.map(
            "Accent.TButton",
            background=[("active", "#9b7525"), ("disabled", "#5b4a2d")]
        )

        style.configure(
            "Horizontal.TProgressbar",
            troughcolor=self.colors["panel2"],
            background=self.colors["accent"],
            bordercolor=self.colors["border"],
            lightcolor=self.colors["accent"],
            darkcolor=self.colors["accent"]
        )

    # =========================
    # UI
    # =========================
    def setup_ui(self):
        self.outer = tk.Frame(
            self.custom_window,
            bg=self.colors["border"],
            highlightthickness=1,
            highlightbackground=self.colors["border"]
        )
        self.outer.pack(fill=tk.BOTH, expand=True)

        # Шапка
        self.title_bar = tk.Frame(self.outer, bg=self.colors["title_bg"], height=34)
        self.title_bar.pack(fill=tk.X, side=tk.TOP)
        self.title_bar.pack_propagate(False)

        self.title_bar.bind("<Button-1>", self.start_move)
        self.title_bar.bind("<B1-Motion>", self.do_move)
        self.title_bar.bind("<Double-Button-1>", self.toggle_maximize)

        title_left = tk.Frame(self.title_bar, bg=self.colors["title_bg"])
        title_left.pack(side=tk.LEFT, fill=tk.Y)

        if self._title_icon_ref:
            self.title_icon = tk.Label(
                title_left,
                image=self._title_icon_ref,
                bg=self.colors["title_bg"],
                bd=0
            )
        else:
            self.title_icon = tk.Label(
                title_left,
                text="◈",
                bg=self.colors["title_bg"],
                fg=self.colors["accent"],
                font=("Segoe UI Symbol", 11, "bold")
            )
        self.title_icon.pack(side=tk.LEFT, padx=(10, 8))

        self.title_label = tk.Label(
            title_left,
            text="LAP - Logs Anti Public",
            bg=self.colors["title_bg"],
            fg=self.colors["text"],
            font=("Segoe UI", 9, "bold")
        )
        self.title_label.pack(side=tk.LEFT)

        for widget in (title_left, self.title_icon, self.title_label):
            widget.bind("<Button-1>", self.start_move)
            widget.bind("<B1-Motion>", self.do_move)
            widget.bind("<Double-Button-1>", self.toggle_maximize)

        title_right = tk.Frame(self.title_bar, bg=self.colors["title_bg"])
        title_right.pack(side=tk.RIGHT, fill=tk.Y)

        self.min_btn = self.create_title_button(title_right, "—", self.minimize_window)
        self.min_btn.pack(side=tk.LEFT)

        self.max_btn = self.create_title_button(title_right, "□", self.toggle_maximize)
        self.max_btn.pack(side=tk.LEFT)

        self.close_btn = self.create_title_button(title_right, "✕", self.close_all, is_close=True)
        self.close_btn.pack(side=tk.LEFT)

        # Контент
        content = tk.Frame(self.outer, bg=self.colors["bg"])
        content.pack(fill=tk.BOTH, expand=True)

        main = ttk.Frame(content, padding=8)
        main.pack(fill=tk.BOTH, expand=True)

        header = ttk.Frame(main, style="Card.TFrame", padding=10)
        header.pack(fill=tk.X, pady=(0, 6))

        title = tk.Label(
            header,
            text="Антипаблик логов по HWID, UUID/ IP",
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Segoe UI", 13, "bold")
        )
        title.pack(anchor="w")

        subtitle = tk.Label(
            header,
            text="Антипаблик для логов, сверяет папки по HWID (Win) UUID (Mac), если в папке нет этих данных, то вы можете сверять по IP",
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Segoe UI", 9)
        )
        subtitle.pack(anchor="w", pady=(2, 0))

        paths_frame = ttk.LabelFrame(main, text="Пути")
        paths_frame.pack(fill=tk.X, pady=(0, 6))

        self.create_path_row(
            paths_frame,
            "Файл базы:",
            self.db_file,
            self.select_db_file,
            "Обзор",
            self.create_new_db,
            "Создать базу",
            row=0
        )

        self.create_path_row(
            paths_frame,
            "Папка новых логов:",
            self.source_folder,
            self.select_source_folder,
            "Обзор",
            None,
            None,
            row=1
        )

        self.create_path_row(
            paths_frame,
            "Папка уников:",
            self.dest_folder,
            self.select_dest_folder,
            "Обзор",
            self.create_dest_folder,
            "Создать папку",
            row=2
        )

        paths_frame.grid_columnconfigure(1, weight=1)

        options_frame = ttk.LabelFrame(main, text="Режим проверки")
        options_frame.pack(fill=tk.X, pady=(0, 6))

        modes_wrap = tk.Frame(options_frame, bg=self.colors["bg"])
        modes_wrap.pack(fill=tk.X, padx=10, pady=(6, 4))

        tk.Radiobutton(
            modes_wrap,
            text="🔵 Только HWID / UUID",
            variable=self.mode_var,
            value="hwid",
            bg=self.colors["bg"],
            fg=self.colors["text"],
            activebackground=self.colors["bg"],
            activeforeground=self.colors["text"],
            selectcolor=self.colors["panel2"],
            highlightthickness=0,
            bd=0,
            relief=tk.FLAT,
            font=("Segoe UI", 9),
            cursor="hand2"
        ).pack(side=tk.LEFT, padx=(0, 14))

        tk.Radiobutton(
            modes_wrap,
            text="🌐 Только IP",
            variable=self.mode_var,
            value="ip",
            bg=self.colors["bg"],
            fg=self.colors["text"],
            activebackground=self.colors["bg"],
            activeforeground=self.colors["text"],
            selectcolor=self.colors["panel2"],
            highlightthickness=0,
            bd=0,
            relief=tk.FLAT,
            font=("Segoe UI", 9),
            cursor="hand2"
        ).pack(side=tk.LEFT, padx=(0, 14))

        tk.Radiobutton(
            modes_wrap,
            text="🟢 Авто",
            variable=self.mode_var,
            value="all",
            bg=self.colors["bg"],
            fg=self.colors["text"],
            activebackground=self.colors["bg"],
            activeforeground=self.colors["text"],
            selectcolor=self.colors["panel2"],
            highlightthickness=0,
            bd=0,
            relief=tk.FLAT,
            font=("Segoe UI", 9),
            cursor="hand2"
        ).pack(side=tk.LEFT)

        info_label = tk.Label(
            options_frame,
            text=(
                "*Логика режима «Авто»:\n"
                "1) Сначала ищется HWID и UUID\n"
                "2) Если HWID и UUID найден - проверка идет только по нему\n"
                "3) Если HWID и UUID отсутствует - начинается проверка по IP"
            ),
            bg=self.colors["bg"],
            fg=self.colors["muted"],
            justify=tk.LEFT,
            font=("Segoe UI", 8)
        )
        info_label.pack(anchor="w", padx=12, pady=(0, 6))

        controls = ttk.Frame(main)
        controls.pack(fill=tk.X, pady=(0, 6))

        self.start_button = ttk.Button(
            controls,
            text="Запустить проверку",
            style="Start.TButton",
            command=self.start_filtering
        )
        self.start_button.pack(side=tk.LEFT, padx=(0, 8))

        self.stop_button = ttk.Button(
            controls,
            text="СТОП",
            style="Stop.TButton",
            command=self.stop_processing,
            state=tk.DISABLED
        )
        self.stop_button.pack(side=tk.LEFT, padx=(0, 8))

        self.clear_log_btn = ttk.Button(
            controls,
            text="Очистить лог",
            command=self.clear_log
        )
        self.clear_log_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.save_debug_btn = ttk.Button(
            controls,
            text="💾 Сохранить debug",
            style="Accent.TButton",
            command=self.save_debug_log
        )
        self.save_debug_btn.pack(side=tk.LEFT)

        progress_frame = ttk.LabelFrame(main, text="Прогресс")
        progress_frame.pack(fill=tk.X, pady=(0, 6))

        self.progress_var = tk.DoubleVar(value=0)
        self.progress_bar = ttk.Progressbar(
            progress_frame,
            variable=self.progress_var,
            maximum=100,
            style="Horizontal.TProgressbar"
        )
        self.progress_bar.pack(fill=tk.X, padx=10, pady=(8, 4))

        self.progress_text_var = tk.StringVar(value="0 / 0")
        self.progress_text_label = tk.Label(
            progress_frame,
            textvariable=self.progress_text_var,
            bg=self.colors["bg"],
            fg=self.colors["muted"],
            font=("Segoe UI", 8)
        )
        self.progress_text_label.pack(anchor="e", padx=10, pady=(0, 6))

        stats_frame = ttk.LabelFrame(main, text="Статистика")
        stats_frame.pack(fill=tk.X, pady=(0, 6))

        stats_inner = ttk.Frame(stats_frame, style="Card.TFrame", padding=4)
        stats_inner.pack(fill=tk.X, padx=4, pady=4)

        self.stat_hwid_label = self.create_stat_label(stats_inner, "HWID / UUID:", "0", 0, 0, self.colors["accent"])
        self.stat_ip_label = self.create_stat_label(stats_inner, "IP:", "0", 0, 1, self.colors["purple"])
        self.stat_moved_label = self.create_stat_label(stats_inner, "Перенесено:", "0", 0, 2, self.colors["green"])
        self.stat_processed_label = self.create_stat_label(stats_inner, "Обработано:", "0", 0, 3, self.colors["text"])

        self.stat_missing_label = self.create_stat_label(stats_inner, "Без файла:", "0", 1, 0, self.colors["yellow"])
        self.stat_duplicate_label = self.create_stat_label(stats_inner, "Дубликаты:", "0", 1, 1, self.colors["orange"])
        self.stat_noid_label = self.create_stat_label(stats_inner, "Без ID:", "0", 1, 2, "#d4a5ff")
        self.stat_error_label = self.create_stat_label(stats_inner, "Ошибки:", "0", 1, 3, self.colors["red"])

        for col in range(4):
            stats_inner.grid_columnconfigure(col, weight=1)

        self.log_frame = ttk.LabelFrame(main, text="Лог событий")

        self.log_area = scrolledtext.ScrolledText(
            self.log_frame,
            height=10,
            wrap=tk.WORD,
            bg=self.colors["log_bg"],
            fg=self.colors["log_fg"],
            insertbackground=self.colors["text"],
            selectbackground="#3e4451",
            selectforeground=self.colors["text"],
            relief=tk.FLAT,
            borderwidth=0,
            font=("Consolas", 9)
        )
        self.log_area.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        self.log_area.tag_config("INFO", foreground="#e6e6e6")
        self.log_area.tag_config("ERROR", foreground="#ff6b6b")
        self.log_area.tag_config("DEBUG", foreground="#8f96a3")
        self.log_area.tag_config("SUCCESS", foreground="#39d98a")
        self.log_area.tag_config("WARNING", foreground="#ffcc66")

        self.status_var = tk.StringVar(value="Готов к работе")
        self.status_bar = tk.Label(
            main,
            textvariable=self.status_var,
            bd=0,
            relief=tk.FLAT,
            anchor=tk.W,
            padx=10,
            pady=5,
            bg=self.colors["status_bg"],
            fg=self.colors["muted"],
            font=("Segoe UI", 8)
        )
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X, pady=(6, 0))

        self.update_log_visibility()

    def update_log_visibility(self):
        try:
            if self.is_maximized:
                if not self.log_frame.winfo_ismapped():
                    self.log_frame.pack(fill=tk.BOTH, expand=True)
            else:
                if self.log_frame.winfo_ismapped():
                    self.log_frame.pack_forget()
        except Exception:
            pass

    def create_title_button(self, parent, text, command, is_close=False):
        btn = tk.Label(
            parent,
            text=text,
            bg=self.colors["title_bg"],
            fg=self.colors["text"],
            width=4,
            height=2,
            font=("Segoe UI Symbol", 10),
            cursor="hand2"
        )

        def on_enter(event):
            btn.config(bg=self.colors["close_hover"] if is_close else self.colors["title_btn_hover"])

        def on_leave(event):
            btn.config(bg=self.colors["title_bg"])

        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", on_leave)
        btn.bind("<Button-1>", lambda e: command())
        return btn

    def create_path_row(self, parent, label_text, variable, browse_cmd, browse_text,
                        extra_cmd, extra_text, row):
        label = ttk.Label(parent, text=label_text)
        label.grid(row=row, column=0, sticky="w", padx=8, pady=5)

        entry = ttk.Entry(parent, textvariable=variable)
        entry.grid(row=row, column=1, sticky="ew", padx=8, pady=5)

        browse_btn = ttk.Button(parent, text=browse_text, command=browse_cmd)
        browse_btn.grid(row=row, column=2, sticky="ew", padx=(0, 6), pady=5)

        if extra_cmd and extra_text:
            extra_btn = ttk.Button(parent, text=extra_text, command=extra_cmd)
            extra_btn.grid(row=row, column=3, sticky="ew", padx=(0, 8), pady=5)

    def create_stat_label(self, parent, title, value, row, col, value_color):
        box = tk.Frame(
            parent,
            bg=self.colors["panel"],
            highlightthickness=1,
            highlightbackground=self.colors["border"]
        )
        box.grid(row=row, column=col, sticky="nsew", padx=4, pady=4)

        lbl_title = tk.Label(
            box,
            text=title,
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Segoe UI", 8)
        )
        lbl_title.pack(anchor="w", padx=8, pady=(5, 1))

        lbl_value = tk.Label(
            box,
            text=value,
            bg=self.colors["panel"],
            fg=value_color,
            font=("Segoe UI", 13, "bold")
        )
        lbl_value.pack(anchor="w", padx=8, pady=(0, 5))

        return lbl_value

    # =========================
    # Лог / обновление UI
    # =========================
    def log(self, message, level="INFO", save_to_debug=True):
        timestamp = datetime.now().strftime("%H:%M:%S")
        line = f"[{timestamp}] {message}"

        if save_to_debug:
            self.debug_log.append(f"{line} [{level}]")

        self.custom_window.after(0, lambda: self._insert_log(line + "\n", level))

    def _insert_log(self, text, level):
        tag = level if level in ("INFO", "ERROR", "DEBUG", "SUCCESS", "WARNING") else "INFO"
        self.log_area.insert(tk.END, text, tag)
        self.log_area.see(tk.END)

    def update_status(self, message):
        self.custom_window.after(0, lambda: self.status_var.set(message))

    def update_progress(self, current, total):
        def _update():
            percent = 0 if total == 0 else (current / total) * 100
            self.progress_var.set(percent)
            self.progress_text_var.set(f"{current} / {total}")
        self.custom_window.after(0, _update)

    def update_stats(self):
        def _update():
            self.stat_hwid_label.config(text=str(self.total_hwid_found))
            self.stat_ip_label.config(text=str(self.total_ip_found))
            self.stat_moved_label.config(text=str(self.total_moved))
            self.stat_missing_label.config(text=str(self.missing_file_count))
            self.stat_duplicate_label.config(text=str(self.duplicate_count))
            self.stat_noid_label.config(text=str(self.no_identifier_count))
            self.stat_error_label.config(text=str(self.error_count))
            self.stat_processed_label.config(text=str(self.processed_count))
        self.custom_window.after(0, _update)

    # =========================
    # Выбор путей
    # =========================
    def select_db_file(self):
        filename = filedialog.askopenfilename(
            title="Выберите файл базы данных",
            filetypes=[("Текстовые файлы", "*.txt"), ("Все файлы", "*.*")]
        )
        if filename:
            self.db_file.set(filename)

    def create_new_db(self):
        filename = filedialog.asksaveasfilename(
            title="Создать новый файл базы",
            defaultextension=".txt",
            filetypes=[("Текстовые файлы", "*.txt"), ("Все файлы", "*.*")]
        )
        if filename:
            try:
                with open(filename, "w", encoding="utf-8") as f:
                    f.write("# База идентификаторов\n")
                    f.write("# Формат: TYPE|VALUE\n")
                    f.write(f"# Создан: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                self.db_file.set(filename)
                messagebox.showinfo("Успешно", "Файл базы создан")
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось создать базу:\n{str(e)}")

    def select_source_folder(self):
        folder = filedialog.askdirectory(title="Выберите папку с новыми папками")
        if folder:
            self.source_folder.set(folder)

    def select_dest_folder(self):
        folder = filedialog.askdirectory(title="Выберите папку для уникальных")
        if folder:
            self.dest_folder.set(folder)

    def create_dest_folder(self):
        path = self.dest_folder.get().strip()
        if not path:
            messagebox.showerror("Ошибка", "Сначала укажите путь для папки назначения")
            return
        try:
            os.makedirs(path, exist_ok=True)
            messagebox.showinfo("Успешно", "Папка назначения готова")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось создать папку:\n{str(e)}")

    # =========================
    # Работа с базой
    # =========================
    def normalize_identifier(self, identifier):
        return identifier.strip()

    def make_db_record(self, id_type, identifier):
        return f"{id_type}|{self.normalize_identifier(identifier)}"

    def load_existing_identifiers(self, db_file):
        existing_records = set()

        if not os.path.exists(db_file):
            return existing_records

        try:
            with open(db_file, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue

                    line = line.split("#", 1)[0].strip()
                    if not line:
                        continue

                    if "|" in line:
                        existing_records.add(line)
                    else:
                        existing_records.add(f"LEGACY|{line}")

            self.log(f"📚 Загружено записей из базы: {len(existing_records)}", "DEBUG")
        except Exception as e:
            self.error_count += 1
            self.log(f"❌ Ошибка загрузки базы: {str(e)}", "ERROR")

        return existing_records

    def identifier_exists(self, existing_records, id_type, identifier):
        record = self.make_db_record(id_type, identifier)
        if record in existing_records:
            return True

        legacy_record = f"LEGACY|{self.normalize_identifier(identifier)}"
        if legacy_record in existing_records:
            return True

        return False

    def save_identifier(self, db_file, id_type, identifier):
        try:
            record = self.make_db_record(id_type, identifier)
            with open(db_file, "a", encoding="utf-8") as f:
                f.write(record + "\n")
            return record
        except Exception as e:
            self.error_count += 1
            self.log(f"❌ Ошибка сохранения в базу: {str(e)}", "ERROR")
            return None

    # =========================
    # Проверки / извлечение ID
    # =========================
    def is_valid_ipv4(self, value):
        if not value:
            return False
        parts = value.strip().split(".")
        if len(parts) != 4:
            return False
        for part in parts:
            if not part.isdigit():
                return False
            num = int(part)
            if num < 0 or num > 255:
                return False
        return True

    def is_valid_uuid(self, value):
        if not value:
            return False
        uuid_pattern = re.compile(
            r"^[0-9A-Fa-f]{8}-"
            r"[0-9A-Fa-f]{4}-"
            r"[0-9A-Fa-f]{4}-"
            r"[0-9A-Fa-f]{4}-"
            r"[0-9A-Fa-f]{12}$"
        )
        return bool(uuid_pattern.match(value.strip()))

    def is_likely_hwid(self, value):
        if not value:
            return False
        value = value.strip()
        if len(value) < 8:
            return False
        return bool(re.fullmatch(r"[0-9A-Fa-f-]{8,}", value))

    def extract_ip_from_text(self, content):
        patterns = [
            r"\b(?:Public\s+IP|External\s+IP|IP|Ip|ip)\s*[:=]\s*(\d{1,3}(?:\.\d{1,3}){3})\b",
            r"\b(\d{1,3}(?:\.\d{1,3}){3})\b"
        ]

        for pattern in patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            for ip in matches:
                ip = ip.strip()
                if self.is_valid_ipv4(ip):
                    return ip
        return None

    def extract_hwid_from_text(self, content):
        key_patterns = [
            (r"\bHardware\s+UUID\s*[:=]\s*([0-9A-Fa-f-]+)", "Hardware UUID"),
            (r"\bHWID\s*[:=]\s*([0-9A-Fa-f-]+)", "HWID"),
            (r"\bUUID\s*[:=]\s*([0-9A-Fa-f-]+)", "UUID"),
        ]

        for pattern, token_type in key_patterns:
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                value = match.group(1).strip()
                if token_type in ("UUID", "Hardware UUID"):
                    if self.is_valid_uuid(value):
                        return value, token_type
                else:
                    if self.is_likely_hwid(value):
                        return value, token_type

        uuid_pattern = r"\b([0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12})\b"
        match = re.search(uuid_pattern, content)
        if match:
            value = match.group(1).strip()
            if self.is_valid_uuid(value):
                return value, "UUID"

        return None, None

    def find_key_recursive(self, data, keys):
        if isinstance(data, dict):
            for k, v in data.items():
                if str(k).lower() in keys and v not in (None, ""):
                    return str(v).strip()
                found = self.find_key_recursive(v, keys)
                if found:
                    return found
        elif isinstance(data, list):
            for item in data:
                found = self.find_key_recursive(item, keys)
                if found:
                    return found
        return None

    def extract_from_json_text_regex(self, content):
        hwid = None
        hwid_type = None
        ip = None

        hwid_patterns = [
            (r'"(?:Hwid|HWID|hwid)"\s*:\s*"([^"]+)"', "HWID"),
            (r'"(?:Uuid|UUID|uuid)"\s*:\s*"([^"]+)"', "UUID"),
            (r'"Hardware\s*UUID"\s*:\s*"([^"]+)"', "Hardware UUID"),
            (r"'(?:Hwid|HWID|hwid)'\s*:\s*'([^']+)'", "HWID"),
            (r"'(?:Uuid|UUID|uuid)'\s*:\s*'([^']+)'", "UUID"),
        ]

        for pattern, token_type in hwid_patterns:
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                candidate = match.group(1).strip()
                if token_type in ("UUID", "Hardware UUID"):
                    if self.is_valid_uuid(candidate):
                        hwid = candidate
                        hwid_type = token_type
                        break
                else:
                    if self.is_likely_hwid(candidate):
                        hwid = candidate
                        hwid_type = token_type
                        break

        ip_patterns = [
            r'"(?:Ip|IP|ip)"\s*:\s*"([^"]+)"',
            r"'(?:Ip|IP|ip)'\s*:\s*'([^']+)'",
        ]

        for pattern in ip_patterns:
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                candidate = match.group(1).strip()
                if self.is_valid_ipv4(candidate):
                    ip = candidate
                    break

        return hwid, ip, hwid_type

    def extract_identifiers_from_file(self, file_path):
        try:
            file_name = os.path.basename(file_path).lower()
            hwid = None
            ip = None
            hwid_type = None

            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()

            if file_name == "pc_info.json":
                try:
                    data = json.loads(content)

                    hwid_candidate = self.find_key_recursive(
                        data,
                        {"hwid", "uuid", "hardware uuid"}
                    )
                    ip_candidate = self.find_key_recursive(
                        data,
                        {"ip"}
                    )

                    if hwid_candidate:
                        if self.is_valid_uuid(hwid_candidate):
                            hwid = hwid_candidate
                            hwid_type = "UUID"
                        elif self.is_likely_hwid(hwid_candidate):
                            hwid = hwid_candidate
                            hwid_type = "HWID"

                    if ip_candidate and self.is_valid_ipv4(ip_candidate):
                        ip = ip_candidate

                    self.log(f"📦 JSON: HWID={hwid}, IP={ip}", "DEBUG")
                    return hwid, ip, hwid_type

                except json.JSONDecodeError:
                    self.log("⚠ JSON битый, переход к regex-анализу", "DEBUG")

                hwid, ip, hwid_type = self.extract_from_json_text_regex(content)
                self.log(f"📦 JSON(regex): HWID={hwid}, IP={ip}", "DEBUG")
                return hwid, ip, hwid_type

            hwid, hwid_type = self.extract_hwid_from_text(content)
            ip = self.extract_ip_from_text(content)
            self.log(f"📄 TXT: {os.path.basename(file_path)} | HWID={hwid} | IP={ip}", "DEBUG")
            return hwid, ip, hwid_type

        except Exception as e:
            self.error_count += 1
            self.log(f"❌ Ошибка чтения файла {os.path.basename(file_path)}: {str(e)}", "ERROR")
            return None, None, None

    # =========================
    # Работа с папками
    # =========================
    def find_info_file(self, folder_path):
        candidate_names = [
            "information.txt",
            "Information.txt",
            "UserInformation.txt",
            "pc_info.json"
        ]

        for file_name in candidate_names:
            full_path = os.path.join(folder_path, file_name)
            if os.path.exists(full_path) and os.path.isfile(full_path):
                return full_path, file_name

        return None, None

    def move_folder(self, folder_path):
        folder_name = os.path.basename(folder_path)
        dest_path = os.path.join(self.dest_folder.get(), folder_name)

        try:
            if not os.path.exists(folder_path):
                self.log(f"⚠ Папка не найдена: {folder_name}", "WARNING")
                return False

            if os.path.abspath(os.path.dirname(folder_path)) == os.path.abspath(self.dest_folder.get()):
                self.log(f"⚠ Папка уже находится в папке уников: {folder_name}", "WARNING")
                return False

            if os.path.exists(dest_path):
                base_name = folder_name
                counter = 1
                while os.path.exists(dest_path):
                    new_name = f"{base_name}_{counter}"
                    dest_path = os.path.join(self.dest_folder.get(), new_name)
                    counter += 1

            shutil.move(folder_path, dest_path)
            self.total_moved += 1
            self.update_stats()
            self.log(f"🚀 Перенесено: {os.path.basename(dest_path)}", "SUCCESS")
            return True

        except Exception as e:
            self.error_count += 1
            self.update_stats()
            self.log(f"❌ Ошибка переноса папки {folder_name}: {str(e)}", "ERROR")
            return False

    # =========================
    # Основная логика
    # =========================
    def validate_paths(self):
        if not self.db_file.get().strip():
            messagebox.showerror("Ошибка", "Не указан файл базы")
            return False

        if not self.source_folder.get().strip():
            messagebox.showerror("Ошибка", "Не указана исходная папка")
            return False

        if not self.dest_folder.get().strip():
            messagebox.showerror("Ошибка", "Не указана папка уников")
            return False

        if not os.path.exists(self.db_file.get()):
            messagebox.showerror("Ошибка", "Файл базы не существует")
            return False

        if not os.path.isdir(self.source_folder.get()):
            messagebox.showerror("Ошибка", "Исходная папка не существует")
            return False

        try:
            os.makedirs(self.dest_folder.get(), exist_ok=True)
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось подготовить папку уников:\n{str(e)}")
            return False

        return True

    def reset_stats(self):
        self.total_hwid_found = 0
        self.total_ip_found = 0
        self.total_moved = 0
        self.missing_file_count = 0
        self.duplicate_count = 0
        self.no_identifier_count = 0
        self.error_count = 0
        self.processed_count = 0
        self.update_stats()
        self.update_progress(0, 0)

    def process_one_folder(self, folder_path, existing_records, mode):
        folder_name = os.path.basename(folder_path)
        self.log(f"📁 Обработка: {folder_name}", "DEBUG")

        info_file, found_file = self.find_info_file(folder_path)

        if not info_file:
            self.missing_file_count += 1
            self.update_stats()
            self.log(f"❌ Нет подходящего файла: {folder_name}", "WARNING")
            return

        self.log(f"📄 Найден файл: {found_file}", "DEBUG")
        hwid, ip, hwid_type = self.extract_identifiers_from_file(info_file)

        if mode == "hwid":
            if hwid:
                id_type = "UUID" if hwid_type in ("UUID", "Hardware UUID") and self.is_valid_uuid(hwid) else "HWID"
                if self.identifier_exists(existing_records, id_type, hwid):
                    self.duplicate_count += 1
                    self.update_stats()
                    self.log(f"⏭️ Дубликат {hwid_type}: {hwid[:20]}...", "DEBUG")
                else:
                    record = self.save_identifier(self.db_file.get(), id_type, hwid)
                    if record:
                        existing_records.add(record)
                        self.total_hwid_found += 1
                        self.update_stats()
                        self.log(f"✅ Новый {hwid_type}: {hwid[:20]}...", "SUCCESS")
                        self.move_folder(folder_path)
            else:
                self.no_identifier_count += 1
                self.update_stats()
                self.log(f"⚠ Не найден HWID / UUID: {folder_name}", "WARNING")
            return

        if mode == "ip":
            if ip:
                if self.identifier_exists(existing_records, "IP", ip):
                    self.duplicate_count += 1
                    self.update_stats()
                    self.log(f"⏭️ Дубликат IP: {ip}", "DEBUG")
                else:
                    record = self.save_identifier(self.db_file.get(), "IP", ip)
                    if record:
                        existing_records.add(record)
                        self.total_ip_found += 1
                        self.update_stats()
                        self.log(f"🌐 Новый IP: {ip}", "SUCCESS")
                        self.move_folder(folder_path)
            else:
                self.no_identifier_count += 1
                self.update_stats()
                self.log(f"⚠ Не найден IP: {folder_name}", "WARNING")
            return

        if hwid:
            id_type = "UUID" if hwid_type in ("UUID", "Hardware UUID") and self.is_valid_uuid(hwid) else "HWID"
            if self.identifier_exists(existing_records, id_type, hwid):
                self.duplicate_count += 1
                self.update_stats()
                self.log(f"⏭️ Дубликат {hwid_type}: {hwid[:20]}...", "DEBUG")
            else:
                record = self.save_identifier(self.db_file.get(), id_type, hwid)
                if record:
                    existing_records.add(record)
                    self.total_hwid_found += 1
                    self.update_stats()
                    self.log(f"✅ Новый {hwid_type}: {hwid[:20]}...", "SUCCESS")
                    self.move_folder(folder_path)
            return

        if ip:
            if self.identifier_exists(existing_records, "IP", ip):
                self.duplicate_count += 1
                self.update_stats()
                self.log(f"⏭️ Дубликат IP: {ip}", "DEBUG")
            else:
                record = self.save_identifier(self.db_file.get(), "IP", ip)
                if record:
                    existing_records.add(record)
                    self.total_ip_found += 1
                    self.update_stats()
                    self.log(f"🌐 Новый IP: {ip}", "SUCCESS")
                    self.move_folder(folder_path)
            return

        self.no_identifier_count += 1
        self.update_stats()
        self.log(f"⚠ Не найден ни HWID / UUID, ни IP: {folder_name}", "WARNING")

    def process_folders(self):
        try:
            self.debug_log = []
            self.reset_stats()
            self.stop_process = False

            existing_records = self.load_existing_identifiers(self.db_file.get())

            folders = [
                f for f in os.listdir(self.source_folder.get())
                if os.path.isdir(os.path.join(self.source_folder.get(), f))
            ]
            folders.sort(key=lambda x: x.lower())

            total_folders = len(folders)
            mode = self.mode_var.get()
            mode_names = {
                "hwid": "Только HWID / UUID",
                "ip": "Только IP",
                "all": "Авто"
            }

            self.log("=" * 60, "INFO")
            self.log("🚀 СТАРТ ОБРАБОТКИ", "INFO")
            self.log(f"📁 Всего папок: {total_folders}", "INFO")
            self.log(f"⚙ Режим: {mode_names.get(mode, mode)}", "INFO")
            self.log("=" * 60, "INFO")

            if total_folders == 0:
                self.update_progress(0, 0)
                self.log("⚠ В исходной папке нет подпапок для обработки", "WARNING")
                return

            for index, folder_name in enumerate(folders, start=1):
                if self.stop_process:
                    self.log("⚠ Обработка остановлена пользователем", "WARNING")
                    break

                folder_path = os.path.join(self.source_folder.get(), folder_name)
                self.processed_count = index
                self.update_stats()
                self.update_progress(index, total_folders)
                self.update_status(f"Обработка: {index}/{total_folders} — {folder_name}")

                self.process_one_folder(folder_path, existing_records, mode)

            self.log("=" * 60, "INFO")
            if self.stop_process:
                self.log("⚠ ОСТАНОВЛЕНО", "WARNING")
            else:
                self.log("✅ ГОТОВО", "SUCCESS")

            self.log(f"📊 Новых HWID / UUID: {self.total_hwid_found}", "INFO")
            self.log(f"📊 Новых IP: {self.total_ip_found}", "INFO")
            self.log(f"📦 Перенесено: {self.total_moved}", "INFO")
            self.log(f"📄 Без файла: {self.missing_file_count}", "INFO")
            self.log(f"🔁 Дубликаты: {self.duplicate_count}", "INFO")
            self.log(f"🚫 Без ID: {self.no_identifier_count}", "INFO")
            self.log(f"❌ Ошибки: {self.error_count}", "INFO")
            self.log("=" * 60, "INFO")

        except Exception as e:
            self.error_count += 1
            self.update_stats()
            self.log(f"❌ Критическая ошибка: {str(e)}", "ERROR")
        finally:
            self.is_processing = False
            self.custom_window.after(0, self.enable_controls)
            self.update_status("Готово")

    # =========================
    # Управление интерфейсом
    # =========================
    def set_controls_state(self, processing):
        self.start_button.config(state=tk.DISABLED if processing else tk.NORMAL)
        self.stop_button.config(state=tk.NORMAL if processing else tk.DISABLED)
        self.clear_log_btn.config(state=tk.DISABLED if processing else tk.NORMAL)
        self.save_debug_btn.config(state=tk.DISABLED if processing else tk.NORMAL)

    def disable_controls(self):
        self.set_controls_state(True)

    def enable_controls(self):
        self.set_controls_state(False)

    def start_filtering(self):
        if self.is_processing:
            messagebox.showwarning("Внимание", "Обработка уже запущена")
            return

        if not self.validate_paths():
            return

        src = os.path.abspath(self.source_folder.get())
        dst = os.path.abspath(self.dest_folder.get())
        if src == dst:
            messagebox.showerror("Ошибка", "Исходная папка и папка уников не должны совпадать")
            return

        self.is_processing = True
        self.disable_controls()
        self.stop_process = False
        self.clear_log_visual_only()

        self.process_thread = threading.Thread(target=self.process_folders, daemon=True)
        self.process_thread.start()
        self.update_status("Обработка...")

    def stop_processing(self):
        if not self.is_processing:
            return

        self.stop_process = True
        self.stop_button.config(state=tk.DISABLED)
        self.update_status("Остановка...")
        self.log("⚠ Отправлен сигнал остановки", "WARNING")

    def clear_log_visual_only(self):
        self.log_area.delete("1.0", tk.END)

    def clear_log(self):
        if self.is_processing:
            messagebox.showwarning("Внимание", "Во время обработки очищать лог нельзя")
            return
        self.clear_log_visual_only()

    # =========================
    # Сохранение debug
    # =========================
    def save_debug_log(self):
        if not self.db_file.get().strip():
            messagebox.showerror("Ошибка", "Сначала укажите файл базы")
            return

        if not self.debug_log:
            messagebox.showinfo("Информация", "Нет данных для сохранения")
            return

        try:
            base_path = os.path.dirname(self.db_file.get())
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            debug_file = os.path.join(base_path, f"debug_log_{timestamp}.txt")

            with open(debug_file, "w", encoding="utf-8") as f:
                f.write("=== DEBUG LOG ===\n")
                f.write(f"Дата: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"Режим: {self.mode_var.get()}\n")
                f.write(f"База: {self.db_file.get()}\n")
                f.write(f"Исходная папка: {self.source_folder.get()}\n")
                f.write(f"Папка уников: {self.dest_folder.get()}\n")
                f.write("=" * 70 + "\n\n")

                for line in self.debug_log:
                    f.write(line + "\n")

            self.log(f"💾 Debug лог сохранен: {debug_file}", "SUCCESS")
            messagebox.showinfo("Успешно", f"Debug лог сохранен:\n{debug_file}")

        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить debug лог:\n{str(e)}")


if __name__ == "__main__":
    set_windows_app_id()
    root = tk.Tk()
    app = HWIDFilterApp(root)
    root.mainloop()