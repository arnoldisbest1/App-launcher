import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import json
import os
import subprocess
import threading
import time

DATA_FILE = os.path.join(os.path.expanduser("~"), ".app_launcher_data.json")

# ── Colour palette ──────────────────────────────────────────────────────────
BG        = "#1e1e2e"
SURFACE   = "#2a2a3e"
SURFACE2  = "#33334a"
ACCENT    = "#7c6af7"
ACCENT_H  = "#9d8fff"
TEXT      = "#e0e0f0"
TEXT_DIM  = "#888899"
SUCCESS   = "#4caf84"
DANGER    = "#e05c6e"
BORDER    = "#3d3d55"
WHITE     = "#ffffff"

FONT      = ("Segoe UI", 10)
FONT_B    = ("Segoe UI", 10, "bold")
FONT_SM   = ("Segoe UI", 9)
FONT_LG   = ("Segoe UI", 13, "bold")
FONT_H    = ("Segoe UI", 16, "bold")


def load_apps():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def save_apps(apps):
    try:
        with open(DATA_FILE, "w") as f:
            json.dump(apps, f, indent=2)
    except Exception:
        pass


class AppLauncher(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("App Launcher")
        self.geometry("560x620")
        self.minsize(480, 500)
        self.configure(bg=BG)
        self.resizable(True, True)

        self.apps = load_apps()
        self.drag_src = None
        self.delay_var = tk.IntVar(value=1)
        self.toast_id = None

        self._build_ui()
        self._refresh_list()

        # Centre on screen
        self.update_idletasks()
        w, h = self.winfo_width(), self.winfo_height()
        x = (self.winfo_screenwidth()  - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"+{x}+{y}")

    # ── UI construction ──────────────────────────────────────────────────────

    def _build_ui(self):
        # Header
        hdr = tk.Frame(self, bg=SURFACE, pady=14)
        hdr.pack(fill="x")
        tk.Label(hdr, text="⚡  App Launcher", font=FONT_H,
                 bg=SURFACE, fg=ACCENT).pack(side="left", padx=20)
        self._count_lbl = tk.Label(hdr, text="0 apps", font=FONT_SM,
                                   bg=SURFACE, fg=TEXT_DIM)
        self._count_lbl.pack(side="right", padx=20)

        # Add-app bar
        add_frame = tk.Frame(self, bg=SURFACE2, pady=12, padx=16)
        add_frame.pack(fill="x", pady=(2, 0))

        tk.Label(add_frame, text="Name", font=FONT_SM,
                 bg=SURFACE2, fg=TEXT_DIM).grid(row=0, column=0, sticky="w", padx=(0,4))
        self.name_var = tk.StringVar()
        name_entry = tk.Entry(add_frame, textvariable=self.name_var,
                              font=FONT, bg=SURFACE, fg=TEXT,
                              insertbackground=TEXT, relief="flat",
                              highlightthickness=1, highlightcolor=ACCENT,
                              highlightbackground=BORDER, width=18)
        name_entry.grid(row=0, column=1, padx=(0,10), ipady=5)
        name_entry.bind("<Return>", lambda e: self.path_entry.focus())

        tk.Label(add_frame, text="Path / URL", font=FONT_SM,
                 bg=SURFACE2, fg=TEXT_DIM).grid(row=0, column=2, sticky="w", padx=(0,4))
        self.path_var = tk.StringVar()
        self.path_entry = tk.Entry(add_frame, textvariable=self.path_var,
                                   font=FONT, bg=SURFACE, fg=TEXT,
                                   insertbackground=TEXT, relief="flat",
                                   highlightthickness=1, highlightcolor=ACCENT,
                                   highlightbackground=BORDER, width=24)
        self.path_entry.grid(row=0, column=3, padx=(0,6), ipady=5)
        self.path_entry.bind("<Return>", lambda e: self._add_app())

        browse_btn = tk.Button(add_frame, text="📂", font=FONT,
                               bg=SURFACE, fg=TEXT_DIM, relief="flat",
                               cursor="hand2", command=self._browse,
                               activebackground=BORDER, activeforeground=TEXT)
        browse_btn.grid(row=0, column=4, padx=(0,6))

        add_btn = tk.Button(add_frame, text="+ Add", font=FONT_B,
                            bg=ACCENT, fg=WHITE, relief="flat",
                            cursor="hand2", command=self._add_app,
                            activebackground=ACCENT_H, activeforeground=WHITE,
                            padx=12, pady=3)
        add_btn.grid(row=0, column=5)

        # Hint
        hint = tk.Label(self,
                        text="Drag rows to reorder  •  Double-click a row to edit  •  Del key removes selected",
                        font=FONT_SM, bg=BG, fg=TEXT_DIM)
        hint.pack(pady=(8, 2))

        # App list (canvas + scrollbar for drag-drop)
        list_outer = tk.Frame(self, bg=BG)
        list_outer.pack(fill="both", expand=True, padx=16, pady=(4, 0))

        self.canvas = tk.Canvas(list_outer, bg=BG, highlightthickness=0)
        sb = ttk.Scrollbar(list_outer, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.list_frame = tk.Frame(self.canvas, bg=BG)
        self._list_win = self.canvas.create_window((0, 0), window=self.list_frame,
                                                   anchor="nw")
        self.list_frame.bind("<Configure>", self._on_frame_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        # Footer (delay + launch)
        footer = tk.Frame(self, bg=SURFACE, pady=12, padx=16)
        footer.pack(fill="x", side="bottom")

        delay_f = tk.Frame(footer, bg=SURFACE)
        delay_f.pack(side="left")
        tk.Label(delay_f, text="Delay between apps:", font=FONT_SM,
                 bg=SURFACE, fg=TEXT_DIM).pack(side="left")
        self._delay_lbl = tk.Label(delay_f, text="1s", font=FONT_SM,
                                   bg=SURFACE, fg=TEXT, width=3)
        self._delay_lbl.pack(side="right")
        tk.Scale(delay_f, from_=0, to=10, orient="horizontal",
                 variable=self.delay_var, command=self._update_delay_label,
                 bg=SURFACE, fg=TEXT, troughcolor=SURFACE2,
                 highlightthickness=0, sliderrelief="flat",
                 activebackground=ACCENT, length=100, showvalue=False
                 ).pack(side="left", padx=6)

        btn_row = tk.Frame(footer, bg=SURFACE)
        btn_row.pack(side="right")

        clear_btn = tk.Button(btn_row, text="Clear all", font=FONT_SM,
                              bg=SURFACE2, fg=TEXT_DIM, relief="flat",
                              cursor="hand2", command=self._clear_all,
                              activebackground=BORDER, padx=10, pady=4)
        clear_btn.pack(side="left", padx=(0, 8))

        launch_btn = tk.Button(btn_row, text="▶  Launch all", font=FONT_B,
                               bg=ACCENT, fg=WHITE, relief="flat",
                               cursor="hand2", command=self._launch_all,
                               activebackground=ACCENT_H, activeforeground=WHITE,
                               padx=16, pady=5)
        launch_btn.pack(side="left")

        # Toast overlay
        self._toast = tk.Label(self, text="", font=FONT_SM,
                               bg=SURFACE2, fg=TEXT,
                               padx=16, pady=6, relief="flat",
                               bd=0)

    # ── List rendering ───────────────────────────────────────────────────────

    def _refresh_list(self):
        for w in self.list_frame.winfo_children():
            w.destroy()

        if not self.apps:
            tk.Label(self.list_frame,
                     text="\n\n🗂️  No apps yet.\nClick '+ Add' or use the Browse button to get started.\n\n",
                     font=FONT, bg=BG, fg=TEXT_DIM, justify="center"
                     ).pack(expand=True)
        else:
            for idx, app in enumerate(self.apps):
                self._make_row(idx, app)

        self._count_lbl.config(
            text=f"{len(self.apps)} app{'s' if len(self.apps) != 1 else ''}")

    def _make_row(self, idx, app):
        row = tk.Frame(self.list_frame, bg=SURFACE, bd=0,
                       highlightthickness=1, highlightbackground=BORDER)
        row.pack(fill="x", pady=4)
        row.app_idx = idx

        # Drag handle
        handle = tk.Label(row, text="⠿", font=("Segoe UI", 14),
                          bg=SURFACE, fg=TEXT_DIM, cursor="fleur", padx=6)
        handle.pack(side="left")

        # Icon based on path
        icon = self._get_icon(app.get("path", ""))
        tk.Label(row, text=icon, font=("Segoe UI", 18),
                 bg=SURFACE, fg=ACCENT).pack(side="left", padx=(0, 8))

        # Info
        info = tk.Frame(row, bg=SURFACE)
        info.pack(side="left", fill="both", expand=True, pady=8)
        tk.Label(info, text=app["name"], font=FONT_B,
                 bg=SURFACE, fg=TEXT, anchor="w").pack(fill="x")
        tk.Label(info, text=app.get("path", ""), font=FONT_SM,
                 bg=SURFACE, fg=TEXT_DIM, anchor="w").pack(fill="x")

        # Action buttons
        actions = tk.Frame(row, bg=SURFACE)
        actions.pack(side="right", padx=8)

        up_btn = tk.Button(actions, text="▲", font=FONT_SM, bg=SURFACE,
                           fg=TEXT_DIM, relief="flat", cursor="hand2",
                           command=lambda i=idx: self._move(i, -1),
                           activebackground=SURFACE2, padx=4)
        up_btn.pack(side="left")

        dn_btn = tk.Button(actions, text="▼", font=FONT_SM, bg=SURFACE,
                           fg=TEXT_DIM, relief="flat", cursor="hand2",
                           command=lambda i=idx: self._move(i, 1),
                           activebackground=SURFACE2, padx=4)
        dn_btn.pack(side="left")

        del_btn = tk.Button(actions, text="✕", font=FONT_SM, bg=SURFACE,
                            fg=DANGER, relief="flat", cursor="hand2",
                            command=lambda i=idx: self._remove(i),
                            activebackground=SURFACE2, padx=6)
        del_btn.pack(side="left")

        # Drag-and-drop bindings
        for w in (row, handle, info):
            w.bind("<ButtonPress-1>",   self._drag_start)
            w.bind("<B1-Motion>",       self._drag_motion)
            w.bind("<ButtonRelease-1>", self._drag_release)

        # Double-click to edit
        for w in (row, info):
            w.bind("<Double-Button-1>", lambda e, i=idx: self._edit_app(i))

        # Delete key
        row.bind("<Delete>", lambda e, i=idx: self._remove(i))

    def _get_icon(self, path):
        p = (path or "").lower()
        if p.startswith("http"):       return "🌐"
        if "chrome" in p:              return "🌐"
        if "spotify" in p:             return "🎵"
        if "code" in p or "vscode" in p: return "💻"
        if any(x in p for x in ("slack","teams","discord","zoom")): return "💬"
        if "steam" in p:               return "🎮"
        if "word" in p or ".doc" in p: return "📝"
        if "excel" in p or ".xls" in p: return "📊"
        if "outlook" in p:             return "📧"
        if any(x in p for x in ("powershell","cmd","terminal","wt.exe")): return "🖥️"
        if "explorer" in p:            return "📁"
        if any(x in p for x in ("vlc","video",".mp4")): return "🎬"
        if "notepad" in p:             return "📄"
        return "🚀"

    # ── Drag-and-drop ────────────────────────────────────────────────────────

    def _drag_start(self, event):
        w = event.widget
        row = self._get_row(w)
        if row:
            self.drag_src = row.app_idx
            row.configure(highlightbackground=ACCENT)

    def _drag_motion(self, event):
        pass  # visual feedback via release

    def _drag_release(self, event):
        if self.drag_src is None:
            return
        # Find target row under cursor
        x = self.winfo_pointerx() - self.list_frame.winfo_rootx()
        y = self.winfo_pointery() - self.list_frame.winfo_rooty()
        target = None
        for child in self.list_frame.winfo_children():
            if hasattr(child, "app_idx"):
                cx, cy = child.winfo_x(), child.winfo_y()
                cw, ch = child.winfo_width(), child.winfo_height()
                if cx <= x <= cx + cw and cy <= y <= cy + ch:
                    target = child.app_idx
                    break
        if target is not None and target != self.drag_src:
            item = self.apps.pop(self.drag_src)
            self.apps.insert(target, item)
            save_apps(self.apps)
            self._refresh_list()
            self._show_toast("Reordered ✓")
        else:
            self._refresh_list()
        self.drag_src = None

    def _get_row(self, widget):
        w = widget
        while w and not hasattr(w, "app_idx"):
            w = getattr(w, "master", None)
        return w

    # ── Canvas helpers ───────────────────────────────────────────────────────

    def _on_frame_configure(self, e):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, e):
        self.canvas.itemconfig(self._list_win, width=e.width)

    def _on_mousewheel(self, e):
        self.canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")

    # ── App operations ───────────────────────────────────────────────────────

    def _add_app(self):
        name = self.name_var.get().strip()
        path = self.path_var.get().strip()
        if not name:
            self._show_toast("⚠️  Enter an app name"); return
        if not path:
            self._show_toast("⚠️  Enter a path or URL"); return
        self.apps.append({"name": name, "path": path})
        save_apps(self.apps)
        self.name_var.set("")
        self.path_var.set("")
        self._refresh_list()
        self._show_toast(f"✓  {name} added")

    def _browse(self):
        path = filedialog.askopenfilename(
            title="Select an application",
            filetypes=[("Executables", "*.exe"), ("All files", "*.*")]
        )
        if path:
            self.path_var.set(path)
            if not self.name_var.get():
                self.name_var.set(os.path.splitext(os.path.basename(path))[0])

    def _remove(self, idx):
        name = self.apps[idx]["name"]
        self.apps.pop(idx)
        save_apps(self.apps)
        self._refresh_list()
        self._show_toast(f"Removed {name}")

    def _move(self, idx, direction):
        ni = idx + direction
        if 0 <= ni < len(self.apps):
            self.apps[idx], self.apps[ni] = self.apps[ni], self.apps[idx]
            save_apps(self.apps)
            self._refresh_list()

    def _clear_all(self):
        if not self.apps:
            return
        if messagebox.askyesno("Clear all", f"Remove all {len(self.apps)} apps?"):
            self.apps = []
            save_apps(self.apps)
            self._refresh_list()
            self._show_toast("List cleared")

    def _edit_app(self, idx):
        app = self.apps[idx]
        win = tk.Toplevel(self)
        win.title("Edit app")
        win.geometry("420x160")
        win.configure(bg=BG)
        win.resizable(False, False)
        win.grab_set()

        tk.Label(win, text="Name", font=FONT_SM, bg=BG, fg=TEXT_DIM).grid(
            row=0, column=0, padx=16, pady=(20, 4), sticky="w")
        name_v = tk.StringVar(value=app["name"])
        tk.Entry(win, textvariable=name_v, font=FONT, bg=SURFACE, fg=TEXT,
                 insertbackground=TEXT, relief="flat",
                 highlightthickness=1, highlightcolor=ACCENT,
                 highlightbackground=BORDER, width=38).grid(
            row=0, column=1, padx=(0, 16), pady=(20, 4), ipady=5)

        tk.Label(win, text="Path", font=FONT_SM, bg=BG, fg=TEXT_DIM).grid(
            row=1, column=0, padx=16, pady=4, sticky="w")
        path_v = tk.StringVar(value=app["path"])
        tk.Entry(win, textvariable=path_v, font=FONT, bg=SURFACE, fg=TEXT,
                 insertbackground=TEXT, relief="flat",
                 highlightthickness=1, highlightcolor=ACCENT,
                 highlightbackground=BORDER, width=38).grid(
            row=1, column=1, padx=(0, 16), pady=4, ipady=5)

        def save_edit():
            n = name_v.get().strip()
            p = path_v.get().strip()
            if n and p:
                self.apps[idx] = {"name": n, "path": p}
                save_apps(self.apps)
                self._refresh_list()
                self._show_toast(f"✓  {n} updated")
            win.destroy()

        tk.Button(win, text="Save", font=FONT_B, bg=ACCENT, fg=WHITE,
                  relief="flat", cursor="hand2", command=save_edit,
                  activebackground=ACCENT_H, padx=20, pady=4).grid(
            row=2, column=1, sticky="e", padx=(0, 16), pady=16)

    def _launch_all(self):
        if not self.apps:
            self._show_toast("⚠️  No apps to launch"); return
        delay = self.delay_var.get()
        self._show_toast(f"Launching {len(self.apps)} app(s)…")

        def runner():
            for i, app in enumerate(self.apps):
                if i > 0:
                    time.sleep(delay)
                path = app.get("path", "")
                try:
                    if path.startswith("http"):
                        import webbrowser
                        webbrowser.open(path)
                    else:
                        subprocess.Popen(path, shell=True)
                except Exception as ex:
                    self.after(0, lambda n=app["name"], e=ex:
                               self._show_toast(f"❌  {n}: {e}"))

        threading.Thread(target=runner, daemon=True).start()

    # ── Delay label ─────────────────────────────────────────────────────────

    def _update_delay_label(self, val):
        v = int(float(val))
        self._delay_lbl.config(text=f"{v}s")

    # ── Toast ────────────────────────────────────────────────────────────────

    def _show_toast(self, msg):
        self._toast.config(text=msg)
        self._toast.place(relx=0.5, rely=0.96, anchor="s")
        if self.toast_id:
            self.after_cancel(self.toast_id)
        self.toast_id = self.after(2500, lambda: self._toast.place_forget())


if __name__ == "__main__":
    app = AppLauncher()
    app.mainloop()
