import ctypes, json, os, random, threading
from datetime import datetime
try:
    import tkinter as tk
    from tkinter import messagebox, ttk
    TK_AVAILABLE = True
except Exception:
    tk = None
    messagebox = None
    ttk = None
    TK_AVAILABLE = False
from openpyxl import load_workbook
from characterworkbench.ui.utils import saves_path


def _n(t): return str(t or "").strip().lower()
def _sf(n, fb="campana"): return "".join(c for c in str(n or "").strip() if c not in '<>:"/\\|?*') or fb

FONT_BTN = "MonExtraBold"
FONT_TITLE = "MonBold"
FONT_BODY = "MonSemiBold"

UI_ROOT_BG = "#120d0d"
UI_PANEL_BG = "#211716"
UI_PANEL_ALT = "#181111"
UI_FIELD_BG = "#2a1d1a"
UI_PAPER_BG = "#d9c0ab"
UI_BORDER = "#8f6a4e"
UI_TEXT = "#f7eee3"
UI_TEXT_SOFT = "#d8c1ad"
UI_PAPER_TEXT = "#3f281d"
UI_ACCENT = "#6b3f36"
UI_ACCENT_ACTIVE = "#875046"
UI_HILITE = "#c79c6d"
UI_LIST_ROW = "#261a18"


if TK_AVAILABLE:
    class RoundedPanel(tk.Canvas):
        def __init__(self, parent, bg_fill=UI_PANEL_BG, border=UI_BORDER, radius=12, padding=8):
            super().__init__(parent, highlightthickness=0, bd=0, bg=parent.cget("bg"))
            self.bg_fill = bg_fill
            self.border = border
            self.radius = radius
            self.padding = padding
            self.inner = tk.Frame(self, bg=bg_fill, bd=0, highlightthickness=0)
            self.inner_id = self.create_window((padding, padding), window=self.inner, anchor="nw")
            self.shadow_id = None
            self.shape_id = None
            self.glow_id = None
            self.inner_border_id = None
            self.bind("<Configure>", self._redraw)

        def _rounded_points(self, x1, y1, x2, y2, r):
            return [
                x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
                x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1
            ]

        def _redraw(self, _e=None):
            w = max(2, self.winfo_width())
            h = max(2, self.winfo_height())
            p = self.padding
            r = min(self.radius, (w - 2) // 2, (h - 2) // 2)
            shadow_pts = self._rounded_points(3, 4, w - 1, h - 1, max(2, r))
            pts = self._rounded_points(1, 1, w - 1, h - 1, r)
            inner_pts = self._rounded_points(6, 6, w - 6, h - 6, max(2, r - 4))
            glow_pts = self._rounded_points(4, 4, w - 4, h - 4, max(2, r - 2))
            if self.shadow_id is None:
                self.shadow_id = self.create_polygon(shadow_pts, smooth=True, fill="#090606", outline="", width=0)
                self.tag_lower(self.shadow_id)
            else:
                self.coords(self.shadow_id, *shadow_pts)
            if self.shape_id is None:
                self.shape_id = self.create_polygon(pts, smooth=True, fill=self.bg_fill, outline=self.border, width=1.0)
                self.tag_lower(self.shape_id)
            else:
                self.coords(self.shape_id, *pts)
            if self.glow_id is None:
                self.glow_id = self.create_polygon(glow_pts, smooth=True, fill="", outline="#b98557", width=0.8)
                self.tag_raise(self.glow_id, self.shape_id)
            else:
                self.coords(self.glow_id, *glow_pts)
            if self.inner_border_id is None:
                self.inner_border_id = self.create_polygon(inner_pts, smooth=True, fill="", outline="#4e3328", width=1.0)
                self.tag_raise(self.inner_border_id, self.shape_id)
            else:
                self.coords(self.inner_border_id, *inner_pts)
            self.coords(self.inner_id, p, p)
            self.itemconfigure(self.inner_id, width=max(1, w - (p * 2)), height=max(1, h - (p * 2)))
else:
    class RoundedPanel:
        def __init__(self, *args, **kwargs):
            self.inner = None


class CampaignNotesWindow:
    def __init__(self, play_sound_cb=None, notes_only=False):
        self.play_sound_cb = play_sound_cb; self.root = None; self.window = None; self.hide_from_capture = False
        self.notes_only = notes_only
        self.npcs_saved = []; self.current_campaign_path = ""; self.current_campaign_name = ""
        self._project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        self._campaign_save_dir = saves_path("campaign_notes"); os.makedirs(self._campaign_save_dir, exist_ok=True)
        self._name_values = []; self._race_values = []; self._job_values = []; self._bestiary_rows = []; self._skills = {}
        self.wrapper = None; self.name_combo = None; self.race_combo = None; self.job_combo = None
        self.bestiary_text = None; self.npcs_canvas = None; self.npcs_container = None; self.npcs_cid = None
        self.notes_text = None; self.hide_btn = None
        self.bestiary_float = None; self.bestiary_drag = None
        self._tk_thread = None
        self._tk_ready = threading.Event()

    def _ps(self):
        if threading.current_thread() is not threading.main_thread():
            return
        if callable(self.play_sound_cb):
            try: self.play_sound_cb()
            except Exception: pass

    def _btn(self, p, text, cmd):
        return tk.Button(
            p,
            text=text,
            command=cmd,
            bg=UI_ACCENT,
            fg=UI_TEXT,
            activebackground=UI_ACCENT_ACTIVE,
            relief="raised",
            borderwidth=0,
            highlightthickness=1,
            highlightbackground=UI_BORDER,
            highlightcolor=UI_HILITE,
            activeforeground=UI_TEXT,
            font=(FONT_BTN, 11),
            padx=10,
            pady=8,
            cursor="hand2",
        )

    def _set_styles(self):
        st = ttk.Style(self.window)
        try: st.theme_use("clam")
        except Exception: pass
        st.configure("RF.TCombobox", fieldbackground=UI_FIELD_BG, background=UI_FIELD_BG, foreground=UI_TEXT, arrowcolor=UI_TEXT, bordercolor=UI_BORDER, padding=4, font=(FONT_BODY, 10))
        st.map("RF.TCombobox", fieldbackground=[("!disabled", UI_FIELD_BG)], foreground=[("!disabled", UI_TEXT)], selectbackground=[("!disabled", UI_ACCENT)], selectforeground=[("!disabled", UI_TEXT)])
        st.configure("RF.Vertical.TScrollbar", background=UI_ACCENT, troughcolor=UI_FIELD_BG, arrowcolor=UI_TEXT_SOFT, bordercolor=UI_FIELD_BG)

    def _panel(self, parent, bg=UI_PANEL_BG):
        return RoundedPanel(parent, bg_fill=bg, border=UI_BORDER, radius=12, padding=8)

    def _inner(self, panel):
        return panel.inner if hasattr(panel, "inner") else panel

    def _scrollbar(self, parent, command):
        return tk.Scrollbar(
            parent,
            orient="vertical",
            command=command,
            relief="flat",
            bd=0,
            highlightthickness=0,
            activebackground=UI_ACCENT_ACTIVE,
            bg=UI_ACCENT,
            troughcolor=UI_FIELD_BG,
            width=10,
        )

    def _enforce(self, _e=None):
        if not self.wrapper: return
        w = self.wrapper.winfo_width()
        if w < 50: return
        l = max(220, int(w * 0.3)); r = max(320, w - l - 12)
        if l + r + 12 > w:
            r = max(280, w - l - 12)
        self.wrapper.grid_columnconfigure(0, minsize=l); self.wrapper.grid_columnconfigure(1, minsize=r)

    def open(self):
        if not TK_AVAILABLE:
            return False
        self._load_excel_data()
        if self._tk_thread is None or not self._tk_thread.is_alive():
            self._tk_ready.clear()
            self._tk_thread = threading.Thread(target=self._run_tk, name="CampaignNotesTk", daemon=True)
            self._tk_thread.start()
            self._tk_ready.wait(timeout=2.0)
            return self._tk_ready.is_set()
        self._tk_call(self._show_existing_window)
        return True

    def _run_tk(self):
        try:
            self.root = tk.Tk()
            self.root.withdraw()
            self._create_window()
            self._tk_ready.set()
            self.root.mainloop()
        except Exception:
            self._tk_ready.set()
        finally:
            self.window = None
            self.root = None

    def _create_window(self):
        self.window = tk.Toplevel(self.root)
        self.window.title("Notas")
        self.window.geometry("900x600")
        self.window.minsize(900, 600)
        self.window.configure(bg=UI_ROOT_BG)
        self.window.protocol("WM_DELETE_WINDOW", self._on_close)
        self._build_ui()
        self._render_bestiary()
        self._render_saved_npcs()

    def _show_existing_window(self):
        if self.window is None:
            self._create_window()
            return
        try:
            self.window.deiconify()
            self.window.lift()
            self.window.focus_force()
        except Exception:
            pass

    def _tk_call(self, fn):
        if self.root is None:
            return
        try:
            self.root.after(0, fn)
        except Exception:
            pass

    def _on_close(self):
        try:
            if self.window is not None:
                self.window.withdraw()
        except Exception:
            pass

    def destroy(self):
        self._tk_call(self._on_close)

    def pump(self):
        return self._tk_thread is not None and self._tk_thread.is_alive()

    def _build_ui(self):
        self._set_styles()
        self.wrapper = tk.Frame(self.window, bg=UI_ROOT_BG)
        self.wrapper.pack(fill="both", expand=True, padx=10, pady=10)
        if self.notes_only:
            self.wrapper.grid_rowconfigure(0, weight=1)
            self.wrapper.grid_columnconfigure(0, weight=1)
            panel = self._panel(self.wrapper, UI_PANEL_BG)
            panel.grid(row=0, column=0, sticky="nsew")
            p = self._inner(panel)
            p.grid_columnconfigure(0, weight=1)
            p.grid_rowconfigure(1, weight=1)
            tk.Label(p, text="Notas de la campaña", bg=UI_PANEL_BG, fg=UI_TEXT, anchor="w", font=(FONT_TITLE, 14)).grid(row=0, column=0, sticky="ew", padx=10, pady=(6, 8))
            np = self._panel(p, UI_FIELD_BG); np.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
            npi = self._inner(np); npi.grid_rowconfigure(0, weight=1); npi.grid_columnconfigure(0, weight=1)
            self.notes_text = tk.Text(npi, wrap="word", bg=UI_PAPER_BG, fg=UI_PAPER_TEXT, insertbackground=UI_PAPER_TEXT, relief="flat", borderwidth=0, font=(FONT_BODY, 11), padx=10, pady=10)
            sbt = self._scrollbar(npi, self.notes_text.yview); self.notes_text.configure(yscrollcommand=sbt.set)
            self.notes_text.grid(row=0, column=0, sticky="nsew"); sbt.grid(row=0, column=1, sticky="ns")
            self._btn(p, "Guardar campaña", self._save_campaign).grid(row=2, column=0, sticky="ew", padx=8, pady=(0, 6))
            self._btn(p, "Cargar campaña", self._open_load_campaign_popup).grid(row=3, column=0, sticky="ew", padx=8, pady=(0, 6))
            self.hide_btn = self._btn(p, "Ocultar de mirones", self._toggle_hide_from_capture)
            self.hide_btn.grid(row=4, column=0, sticky="ew", padx=8, pady=(0, 8))
            return
        self.wrapper.grid_rowconfigure(0, weight=1)
        self.wrapper.grid_columnconfigure(0, weight=3, minsize=240)
        self.wrapper.grid_columnconfigure(1, weight=7, minsize=420)
        self.wrapper.bind("<Configure>", self._enforce)

        left = self._panel(self.wrapper, UI_PANEL_BG)
        right = self._panel(self.wrapper, UI_PANEL_BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        left_in = self._inner(left)
        right_in = self._inner(right)

        left_in.grid_columnconfigure(0, weight=1)
        left_in.grid_rowconfigure(8, weight=1, minsize=120)
        tk.Label(left_in, text="Notas", bg=UI_PANEL_BG, fg=UI_TEXT, anchor="center", font=(FONT_TITLE, 18)).grid(row=0, column=0, sticky="ew", padx=10, pady=(6, 12))
        self._btn(left_in, "NPC Random", self._npc_random).grid(row=1, column=0, sticky="ew", padx=8, pady=(0, 8))
        self.name_combo = self._combo(left_in, 2, "Nombre", self._name_values, (FONT_BODY, 9))
        self.race_combo = self._combo(left_in, 3, "Raza", self._race_values, (FONT_BODY, 10))
        self.job_combo = self._combo(left_in, 4, "Oficio", self._job_values, (FONT_BODY, 10))
        self.name_combo.bind("<Tab>", lambda e: self._focus(self.race_combo))
        self.race_combo.bind("<Tab>", lambda e: self._focus(self.job_combo))
        self.job_combo.bind("<Tab>", lambda e: self._focus(self.name_combo))
        self._btn(left_in, "Guardar", self._save_npc).grid(row=5, column=0, sticky="ew", padx=8, pady=(2, 10))

        self._btn(left_in, "Bestiario", self._open_bestiary_window).grid(row=6, column=0, sticky="ew", padx=8, pady=(0, 8))
        tk.Label(left_in, text="NPCs", bg=UI_PANEL_BG, fg=UI_TEXT, anchor="w", font=(FONT_TITLE, 12)).grid(row=7, column=0, sticky="ew", padx=10, pady=(0, 6))
        n = self._panel(left_in, UI_FIELD_BG)
        n.grid(row=8, column=0, sticky="nsew", padx=8, pady=(0, 8))
        ni = self._inner(n)
        ni.grid_rowconfigure(0, weight=1)
        ni.grid_columnconfigure(0, weight=1)
        self.npcs_canvas = tk.Canvas(ni, bg=UI_FIELD_BG, highlightthickness=0, bd=0)
        sbn = self._scrollbar(ni, self.npcs_canvas.yview)
        self.npcs_canvas.configure(yscrollcommand=sbn.set)
        self.npcs_canvas.grid(row=0, column=0, sticky="nsew")
        sbn.grid(row=0, column=1, sticky="ns")
        self.npcs_container = tk.Frame(self.npcs_canvas, bg=UI_FIELD_BG)
        self.npcs_cid = self.npcs_canvas.create_window((0, 0), window=self.npcs_container, anchor="nw")
        self.npcs_container.bind("<Configure>", lambda _e: self.npcs_canvas.configure(scrollregion=self.npcs_canvas.bbox("all")))
        self.npcs_canvas.bind("<Configure>", lambda e: self.npcs_canvas.itemconfigure(self.npcs_cid, width=e.width))
        self.bestiary_text = None

        right_in.grid_columnconfigure(0, weight=1)
        right_in.grid_rowconfigure(1, weight=1)
        tk.Label(right_in, text="Notas de la campaña", bg=UI_PANEL_BG, fg=UI_TEXT, anchor="w", font=(FONT_TITLE, 14)).grid(row=0, column=0, sticky="ew", padx=10, pady=(6, 8))
        np = self._panel(right_in, UI_FIELD_BG)
        np.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
        npi = self._inner(np)
        npi.grid_rowconfigure(0, weight=1)
        npi.grid_columnconfigure(0, weight=1)
        self.notes_text = tk.Text(npi, wrap="word", bg=UI_PAPER_BG, fg=UI_PAPER_TEXT, insertbackground=UI_PAPER_TEXT, relief="flat", borderwidth=0, font=(FONT_BODY, 11), padx=10, pady=10)
        sbt = self._scrollbar(npi, self.notes_text.yview)
        self.notes_text.configure(yscrollcommand=sbt.set)
        self.notes_text.grid(row=0, column=0, sticky="nsew")
        sbt.grid(row=0, column=1, sticky="ns")
        self._btn(right_in, "Guardar campaña", self._save_campaign).grid(row=2, column=0, sticky="ew", padx=8, pady=(0, 6))
        self._btn(right_in, "Cargar campaña", self._open_load_campaign_popup).grid(row=3, column=0, sticky="ew", padx=8, pady=(0, 6))
        self.hide_btn = self._btn(right_in, "Ocultar de mirones", self._toggle_hide_from_capture)
        self.hide_btn.grid(row=4, column=0, sticky="ew", padx=8, pady=(0, 8))

    def _combo(self, parent, row, label, values, font):
        c = tk.Frame(parent, bg=UI_PANEL_BG)
        c.grid(row=row, column=0, sticky="ew", padx=10, pady=(0, 6))
        c.grid_columnconfigure(0, weight=1)
        tk.Label(c, text=label, bg=UI_PANEL_BG, fg=UI_TEXT_SOFT, anchor="w", font=(FONT_BODY, 10)).grid(row=0, column=0, sticky="ew")
        box = tk.Frame(c, bg=UI_FIELD_BG, bd=0, highlightthickness=1, highlightbackground=UI_BORDER, height=30)
        box.grid(row=1, column=0, sticky="ew")
        box.grid_propagate(False)
        box.grid_columnconfigure(0, weight=1)
        entry = tk.Entry(
            box,
            bg=UI_FIELD_BG,
            fg=UI_TEXT,
            insertbackground=UI_TEXT,
            relief="flat",
            bd=0,
            font=font,
        )
        entry.grid(row=0, column=0, sticky="ew", padx=6, pady=4)
        popup = tk.Toplevel(self.window)
        popup.withdraw()
        popup.overrideredirect(True)
        lb = tk.Listbox(popup, bg=UI_FIELD_BG, fg=UI_TEXT, selectbackground=UI_ACCENT, selectforeground=UI_TEXT, relief="flat", highlightthickness=1, highlightbackground=UI_BORDER, font=(FONT_BODY, 10))
        lb.pack(fill="both", expand=True)

        def hide_popup():
            popup.withdraw()

        def update_popup(_e=None):
            text = entry.get().strip().lower()
            opts = [v for v in values if text in v.lower()] if text else values[:20]
            lb.delete(0, "end")
            for v in opts[:20]:
                lb.insert("end", v)
            if not opts or not entry.focus_get():
                hide_popup()
                return
            x = entry.winfo_rootx()
            y = entry.winfo_rooty() + entry.winfo_height()
            w = max(entry.winfo_width(), 180)
            h = min(160, max(24, (len(opts[:20]) * 20) + 4))
            popup.geometry(f"{w}x{h}+{x}+{y}")
            popup.deiconify()
            popup.lift()

        def choose(_e=None):
            sel = lb.curselection()
            if not sel:
                return
            entry.delete(0, "end")
            entry.insert(0, lb.get(sel[0]))
            hide_popup()
            return "break"

        entry.bind("<KeyRelease>", update_popup)
        entry.bind("<FocusOut>", lambda _e: self.window.after(120, hide_popup))
        lb.bind("<ButtonRelease-1>", choose)
        lb.bind("<Return>", choose)
        entry._rf_popup = popup
        return entry

    def _focus(self, w): w.focus_set(); return "break"
    def _path(self, fn): return os.path.join(self._project_root, "data", fn)
    def _idx(self, headers, keys):
        ks = {_n(k) for k in keys}
        for i, h in enumerate(headers):
            if _n(h) in ks: return i
        return None

    def _load_excel_data(self):
        self._name_values = []; self._race_values = []; self._job_values = []; self._bestiary_rows = []; self._skills = {}
        cp = self._path("characters.xlsx")
        if os.path.exists(cp):
            try:
                wb = load_workbook(cp, data_only=True); ws = wb["NPCs"] if "NPCs" in wb.sheetnames else wb[wb.sheetnames[0]]; h = [str(c.value or "").strip() for c in ws[1]]
                i1 = self._idx(h, {"nombre"}); i2 = self._idx(h, {"raza"}); i3 = self._idx(h, {"oficio"}); n = set(); r = set(); o = set()
                for row in ws.iter_rows(min_row=2, values_only=True):
                    if i1 is not None and row[i1]: n.add(str(row[i1]).strip())
                    if i2 is not None and row[i2]: r.add(str(row[i2]).strip())
                    if i3 is not None and row[i3]: o.add(str(row[i3]).strip())
                self._name_values = sorted(n); self._race_values = sorted(r); self._job_values = sorted(o)
            except Exception: pass
        bp = self._path("loot_enemigos.xlsx")
        if os.path.exists(bp):
            try:
                wb = load_workbook(bp, data_only=True); ws = wb["Bestiario"] if "Bestiario" in wb.sheetnames else wb[wb.sheetnames[0]]; h = [str(c.value or "").strip() for c in ws[1]]
                inm = self._idx(h, {"nombre"}); iac = self._idx(h, {"ac"}); ihp = self._idx(h, {"hp"}); ivel = self._idx(h, {"velocidad"}); idm = self._idx(h, {"daÃ±o", "dano"}); iv = self._idx(h, {"ventajas"}); ir = self._idx(h, {"rango"})
                for row in ws.iter_rows(min_row=2, values_only=True):
                    nm = str(row[inm] or "").strip() if inm is not None else ""
                    if not nm: continue
                    self._bestiary_rows.append({"Nombre": nm, "AC": str(row[iac] or "").strip() if iac is not None else "", "HP": str(row[ihp] or "").strip() if ihp is not None else "", "Velocidad": str(row[ivel] or "").strip() if ivel is not None else "", "Dano": str(row[idm] or "").strip() if idm is not None else "", "Ventajas": str(row[iv] or "").strip() if iv is not None else "", "Rango": str(row[ir] or "").strip() if ir is not None else ""})
                if "Habilidades" in wb.sheetnames:
                    wh = wb["Habilidades"]; hh = [str(c.value or "").strip() for c in wh[1]]; hn = self._idx(hh, {"nombre"}); hd = self._idx(hh, {"descripcion", "descripciÃ³n"}); hc = self._idx(hh, {"criatura"})
                    for row in wh.iter_rows(min_row=2, values_only=True):
                        cr = str(row[hc] or "").strip() if hc is not None else ""
                        if not cr: continue
                        self._skills.setdefault(_n(cr), []).append({"Nombre": str(row[hn] or "").strip() if hn is not None else "", "Descripcion": str(row[hd] or "").strip() if hd is not None else ""})
            except Exception: pass

    def _npc_random(self):
        self._ps()
        if self._name_values:
            self.name_combo.delete(0, "end")
            self.name_combo.insert(0, random.choice(self._name_values))
        if self._race_values:
            self.race_combo.delete(0, "end")
            self.race_combo.insert(0, random.choice(self._race_values))
        if self._job_values:
            self.job_combo.delete(0, "end")
            self.job_combo.insert(0, random.choice(self._job_values))

    def _save_npc(self):
        self._ps(); npc = {"nombre": self.name_combo.get().strip(), "raza": self.race_combo.get().strip(), "oficio": self.job_combo.get().strip()}
        if not any(npc.values()): return
        self.npcs_saved.append(npc); self._render_saved_npcs()

    def _render_saved_npcs(self):
        if self.npcs_container is None: return
        for c in self.npcs_container.winfo_children(): c.destroy()
        if not self.npcs_saved:
            tk.Label(self.npcs_container, text="No hay NPCs guardados.", bg=UI_FIELD_BG, fg=UI_TEXT_SOFT, anchor="w", font=(FONT_BODY, 10)).pack(fill="x", padx=8, pady=8); return
        for i, npc in enumerate(self.npcs_saved):
            row = tk.Frame(self.npcs_container, bg=UI_LIST_ROW, highlightthickness=1, highlightbackground=UI_BORDER)
            row.pack(fill="x", padx=6, pady=3)
            tk.Button(row, text=npc.get("nombre") or "(Sin nombre)", command=lambda x=i: self._del_npc(x), bg=UI_LIST_ROW, fg=UI_HILITE, activebackground=UI_ACCENT, relief="flat", borderwidth=0, anchor="w", font=(FONT_TITLE, 9), padx=4, pady=0).pack(fill="x")
            tk.Label(row, text=f"{npc.get('raza','')} | {npc.get('oficio','')}", bg=UI_LIST_ROW, fg=UI_TEXT_SOFT, anchor="w", font=(FONT_BODY, 8)).pack(fill="x", padx=4, pady=(0, 1))
        self._bind_canvas_mousewheel(self.npcs_canvas)

    def _bind_canvas_mousewheel(self, canvas):
        def _wheel(event):
            delta = 0
            if hasattr(event, "delta") and event.delta:
                delta = -1 * int(event.delta / 120)
            elif getattr(event, "num", None) == 4:
                delta = -1
            elif getattr(event, "num", None) == 5:
                delta = 1
            if delta != 0:
                canvas.yview_scroll(delta, "units")
            return "break"
        def _bind(_e=None):
            canvas.bind_all("<MouseWheel>", _wheel)
            canvas.bind_all("<Button-4>", _wheel)
            canvas.bind_all("<Button-5>", _wheel)
        def _unbind(_e=None):
            canvas.unbind_all("<MouseWheel>")
            canvas.unbind_all("<Button-4>")
            canvas.unbind_all("<Button-5>")
        canvas.bind("<Enter>", _bind)
        canvas.bind("<Leave>", _unbind)

    def _del_npc(self, i):
        self._ps()
        if 0 <= i < len(self.npcs_saved) and messagebox.askyesno("Eliminar NPC", f"Borrar '{self.npcs_saved[i].get('nombre','NPC')}'?"): del self.npcs_saved[i]; self._render_saved_npcs()

    def _render_bestiary(self):
        if self.bestiary_text is None: return
        t = self.bestiary_text; t.configure(state="normal"); t.delete("1.0", "end")
        if not self._bestiary_rows: t.insert("end", "No se encontraron criaturas en data/loot_enemigos.xlsx (hoja Bestiario).\n"); t.configure(state="disabled"); return
        for c in self._bestiary_rows:
            n = c.get("Nombre", ""); t.insert("end", f"{n}\n", ("cn",)); t.insert("end", "Detalles de combate:\n", ("lb",))
            t.insert("end", f"HP: {c.get('HP','')}\n"); t.insert("end", f"AC: {c.get('AC','')}\n"); t.insert("end", f"Velocidad: {c.get('Velocidad','')}\n"); t.insert("end", f"Daño sin arma: {c.get('Dano','')}\n")
            t.insert("end", f"Ventajas/Desventajas: {c.get('Ventajas','')}\n"); t.insert("end", f"Rango de deteccion: {c.get('Rango','')}\n"); t.insert("end", "Habilidades:\n", ("lb",))
            sk = self._skills.get(_n(n), [])
            if not sk: t.insert("end", "Sin habilidades registradas.\n")
            else:
                for s in sk: t.insert("end", f"{s.get('Nombre','')}: ", ("sn",)); t.insert("end", f"{s.get('Descripcion','')}\n")
            t.insert("end", "\n")
        t.configure(state="disabled")

    def _open_bestiary_window(self):
        if self.window is None:
            return
        if self.bestiary_float is not None and self.bestiary_float.winfo_exists():
            self.bestiary_float.lift()
            return
        parent = self.wrapper if self.wrapper is not None else self.window
        panel = tk.Frame(parent, bg=UI_PANEL_BG, bd=0, highlightthickness=1, highlightbackground=UI_BORDER)
        panel.place(x=24, y=24, width=300, height=500)
        self.bestiary_float = panel

        title = tk.Frame(panel, bg=UI_ACCENT, height=30)
        title.pack(fill="x")
        title.pack_propagate(False)
        tk.Label(title, text="Bestiario", bg=UI_ACCENT, fg=UI_TEXT, font=(FONT_TITLE, 10), anchor="w").pack(side="left", fill="x", expand=True, padx=8)
        tk.Button(title, text="X", command=lambda: panel.destroy(), bg=UI_ACCENT, fg=UI_TEXT, relief="flat", borderwidth=0, font=(FONT_BTN, 9), width=3, activebackground=UI_ACCENT_ACTIVE).pack(side="right", padx=6, pady=3)

        body = tk.Frame(panel, bg=UI_FIELD_BG)
        body.pack(fill="both", expand=True, padx=8, pady=8)
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=1)
        self.bestiary_text = tk.Text(body, wrap="word", bg=UI_PAPER_BG, fg=UI_PAPER_TEXT, insertbackground=UI_PAPER_TEXT, relief="flat", borderwidth=0, font=(FONT_BODY, 10), padx=10, pady=10)
        sb = self._scrollbar(body, self.bestiary_text.yview)
        self.bestiary_text.configure(yscrollcommand=sb.set, state="disabled")
        self.bestiary_text.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")
        self.bestiary_text.tag_configure("cn", foreground=UI_HILITE)
        self.bestiary_text.tag_configure("sn", foreground="#cdb4ff")
        self.bestiary_text.tag_configure("lb", foreground=UI_TEXT)
        self._render_bestiary()

        def start_drag(event):
            self.bestiary_drag = (event.x_root, event.y_root, panel.winfo_x(), panel.winfo_y())
            return "break"

        def on_drag(event):
            if not self.bestiary_drag:
                return "break"
            sx, sy, ox, oy = self.bestiary_drag
            nx = ox + (event.x_root - sx)
            ny = oy + (event.y_root - sy)
            pw = parent.winfo_width()
            ph = parent.winfo_height()
            nx = max(0, min(nx, max(0, pw - 300)))
            ny = max(0, min(ny, max(0, ph - 500)))
            panel.place(x=nx, y=ny, width=300, height=500)
            return "break"

        title.bind("<Button-1>", start_drag)
        title.bind("<B1-Motion>", on_drag)
        for child in title.winfo_children():
            if isinstance(child, tk.Button):
                continue
            child.bind("<Button-1>", start_drag)
            child.bind("<B1-Motion>", on_drag)

    def _modal_choice(self, title, message, options):
        result = {"value": None}
        pop = tk.Toplevel(self.window)
        pop.title(title)
        pop.geometry("520x220")
        pop.configure(bg=UI_PANEL_BG)
        pop.transient(self.window)
        pop.grab_set()
        tk.Label(pop, text=message, bg=UI_PANEL_BG, fg=UI_TEXT, font=(FONT_BODY, 10), justify="left", anchor="w").pack(fill="x", padx=12, pady=(12, 8))
        row = tk.Frame(pop, bg=UI_PANEL_BG)
        row.pack(fill="x", padx=12, pady=(0, 12))
        for text, value in options:
            self._btn(row, text, lambda v=value: (result.__setitem__("value", v), pop.destroy())).pack(side="left", fill="x", expand=True, padx=4)
        pop.wait_window()
        return result["value"]

    def _modal_text_input(self, title, label):
        result = {"value": None}
        pop = tk.Toplevel(self.window)
        pop.title(title)
        pop.geometry("400x200")
        pop.configure(bg=UI_PANEL_BG)
        pop.resizable(False, False)
        pop.transient(self.window)
        pop.grab_set()

        pop.grid_columnconfigure(0, weight=1)
        pop.grid_rowconfigure(0, weight=0)
        pop.grid_rowconfigure(1, weight=0)
        pop.grid_rowconfigure(2, weight=1)
        pop.grid_rowconfigure(3, weight=0)

        tk.Label(
            pop,
            text=label,
            bg=UI_PANEL_BG,
            fg=UI_TEXT,
            font=(FONT_BODY, 10),
            anchor="w",
        ).grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 8))

        p = tk.Frame(pop, bg=UI_FIELD_BG, bd=0, highlightthickness=1, highlightbackground=UI_BORDER, height=40)
        p.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 10))
        p.grid_propagate(False)
        p.grid_columnconfigure(0, weight=1)
        pi = p
        pi.grid_columnconfigure(0, weight=1)
        entry = tk.Entry(
            pi,
            bg=UI_FIELD_BG,
            fg=UI_TEXT,
            insertbackground=UI_TEXT,
            relief="flat",
            bd=0,
            font=(FONT_BODY, 11),
        )
        entry.grid(row=0, column=0, sticky="ew", padx=6, pady=6)
        entry.focus_set()

        row = tk.Frame(pop, bg=UI_PANEL_BG)
        row.grid(row=3, column=0, sticky="ew", padx=12, pady=(0, 12))
        row.grid_columnconfigure(0, weight=1)
        row.grid_columnconfigure(1, weight=1)
        self._btn(
            row,
            "Guardar",
            lambda: (result.__setitem__("value", entry.get().strip()), pop.destroy()),
        ).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self._btn(row, "Cancelar", lambda: pop.destroy()).grid(row=0, column=1, sticky="ew")

        entry.bind("<Return>", lambda _e: (result.__setitem__("value", entry.get().strip()), pop.destroy()))
        entry.bind("<Escape>", lambda _e: pop.destroy())
        pop.wait_window()
        return result["value"]

    def _payload(self, name):
        return {"name": name, "saved_at": datetime.now().isoformat(timespec="seconds"), "notes": self.notes_text.get("1.0", "end-1c") if self.notes_text else "", "npcs": self.npcs_saved}

    def _save_campaign(self):
        self._ps(); name = ""; path = ""
        if self.current_campaign_path and os.path.exists(self.current_campaign_path):
            ch = self._modal_choice(
                "Guardar campaña",
                "Hay una campaña cargada.\n\n¿Qué deseas hacer?",
                [("Reescribir actual", "overwrite"), ("Crear nueva", "new"), ("Cancelar", "cancel")],
            )
            if ch != "overwrite" and ch != "new": return
            if ch == "overwrite":
                name = self.current_campaign_name or os.path.splitext(os.path.basename(self.current_campaign_path))[0]
                path = self.current_campaign_path
            else:
                name = self._modal_text_input("Guardar campaña", "Nombre de la nueva campaña:")
                if not name: return
                path = os.path.join(self._campaign_save_dir, f"{_sf(name)}.json")
        else:
            name = self._modal_text_input("Guardar campaña", "Nombre de la campaña:")
            if not name: return
            path = os.path.join(self._campaign_save_dir, f"{_sf(name)}.json")
        if os.path.exists(path) and path != self.current_campaign_path:
            ov = self._modal_choice("Sobrescribir", "Ya existe una campaña con ese nombre.", [("Sobrescribir", True), ("Cancelar", False)])
            if not ov: return
        with open(path, "w", encoding="utf-8") as f: json.dump(self._payload(name), f, ensure_ascii=False, indent=2)
        self.current_campaign_path = path; self.current_campaign_name = name
        self._modal_choice("Guardado", "Campaña guardada.", [("Cerrar", "ok")])

    def _list(self):
        out = []
        if not os.path.isdir(self._campaign_save_dir): return out
        for fn in os.listdir(self._campaign_save_dir):
            if not fn.lower().endswith(".json"): continue
            p = os.path.join(self._campaign_save_dir, fn); nm = os.path.splitext(fn)[0]; dt = ""
            try:
                with open(p, "r", encoding="utf-8") as f: d = json.load(f)
                nm = d.get("name") or nm; dt = d.get("saved_at", "")
            except Exception: pass
            out.append({"name": nm, "saved_at": dt, "path": p})
        out.sort(key=lambda x: x["name"].lower()); return out

    def _fdt(self, i):
        if not i: return "Sin fecha"
        try: return datetime.fromisoformat(i).strftime("%Y-%m-%d %H:%M")
        except Exception: return "Sin fecha"

    def _open_load_campaign_popup(self):
        self._ps(); pop = tk.Toplevel(self.window); pop.title("Campañas guardadas"); pop.geometry("560x380"); pop.configure(bg=UI_PANEL_BG); pop.transient(self.window); pop.grab_set()
        tk.Label(pop, text="Selecciona una campaña", bg=UI_PANEL_BG, fg=UI_TEXT, font=(FONT_TITLE, 11), anchor="w").pack(fill="x", padx=10, pady=(10, 6))
        box = self._panel(pop, UI_FIELD_BG); box.pack(fill="both", expand=True, padx=10, pady=(0, 8)); bi = self._inner(box); bi.grid_rowconfigure(0, weight=1); bi.grid_columnconfigure(0, weight=1)
        lb = tk.Listbox(bi, bg=UI_FIELD_BG, fg="#fff", selectbackground="#5a1e2f", selectforeground="#fff", relief="flat", borderwidth=0, highlightthickness=0, font=(FONT_BODY, 10))
        sb = self._scrollbar(bi, lb.yview); lb.configure(yscrollcommand=sb.set); lb.grid(row=0, column=0, sticky="nsew"); sb.grid(row=0, column=1, sticky="ns")
        items = []
        def refresh_items():
            items.clear()
            lb.delete(0, "end")
            data = self._list()
            for it in data:
                items.append(it)
                lb.insert("end", f"{it['name']}  [{self._fdt(it['saved_at'])}]")
        refresh_items()
        row = tk.Frame(pop, bg=UI_PANEL_BG); row.pack(fill="x", padx=10, pady=(0, 10))
        def sel():
            if not lb.curselection(): return None
            i = lb.curselection()[0]
            return items[i] if 0 <= i < len(items) else None
        def do_delete():
            it = sel()
            if not it:
                return
            q = self._modal_choice("Eliminar", "No podras recuperar los datos", [("Eliminar", True), ("Cancelar", False)])
            if not q:
                return
            if os.path.exists(it["path"]):
                os.remove(it["path"])
            refresh_items()
        self._btn(row, "Cargar", lambda: self._open_action_popup(sel(), pop) if sel() else None).pack(side="left", fill="x", expand=True, padx=(0, 6))
        self._btn(row, "Eliminar", do_delete).pack(side="left", fill="x", expand=True, padx=(0, 6))
        self._btn(row, "Cerrar", pop.destroy).pack(side="left", fill="x", expand=True)

    def _open_action_popup(self, it, list_pop):
        self._ps()
        if not it: return
        c = tk.Toplevel(list_pop); c.title("Confirmar"); c.geometry("480x220"); c.configure(bg="#1b202b"); c.transient(list_pop); c.grab_set()
        tk.Label(c, text=f"Campaña seleccionada:\n{it['name']}", bg=UI_PANEL_BG, fg=UI_TEXT, font=(FONT_TITLE, 11), justify="center").pack(fill="x", padx=10, pady=(14, 12))
        row = tk.Frame(c, bg="#1b202b"); row.pack(fill="x", padx=10, pady=(0, 10))
        def ld(): self._ps(); self._load_file(it["path"]); c.destroy(); list_pop.destroy()
        def dl():
            self._ps()
            q = self._modal_choice("Eliminar", "No podras recuperar los datos", [("Eliminar", True), ("Cancelar", False)])
            if not q: c.destroy(); return
            if os.path.exists(it["path"]): os.remove(it["path"])
            c.destroy(); list_pop.destroy(); self._open_load_campaign_popup()
        self._btn(row, "Cargar", ld).pack(side="left", fill="x", expand=True, padx=(0, 6))
        self._btn(row, "Eliminar", dl).pack(side="left", fill="x", expand=True, padx=(0, 6))
        self._btn(row, "Regresar", lambda: (self._ps(), c.destroy())).pack(side="left", fill="x", expand=True)

    def _load_file(self, path):
        if not os.path.exists(path): return
        try:
            with open(path, "r", encoding="utf-8") as f: d = json.load(f)
        except Exception: return
        self.current_campaign_path = path; self.current_campaign_name = d.get("name") or os.path.splitext(os.path.basename(path))[0]
        self.npcs_saved = list(d.get("npcs", []))
        if self.notes_text is not None: self.notes_text.delete("1.0", "end"); self.notes_text.insert("1.0", d.get("notes", ""))
        self._render_saved_npcs()

    def _toggle_hide_from_capture(self):
        self._ps()
        if self.window is None: return
        hwnd = int(self.window.winfo_id()); ok = self._set_display_affinity(hwnd, enable=not self.hide_from_capture)
        if not ok:
            self._modal_choice("No compatible", "No fue posible cambiar el modo de captura.", [("Cerrar", "ok")])
            return
        self.hide_from_capture = not self.hide_from_capture
        if self.hide_btn is not None: self.hide_btn.configure(text="Mostrar en grabación" if self.hide_from_capture else "Ocultar de mirones")

    def _set_display_affinity(self, hwnd, enable):
        if os.name != "nt": return False
        try:
            user32 = ctypes.windll.user32
            user32.GetAncestor.restype = ctypes.c_void_p
            root_hwnd = user32.GetAncestor(ctypes.c_void_p(hwnd), 2) or hwnd
            if not enable:
                return bool(user32.SetWindowDisplayAffinity(ctypes.c_void_p(root_hwnd), 0x0))
            if user32.SetWindowDisplayAffinity(ctypes.c_void_p(root_hwnd), 0x11):
                return True
            return bool(user32.SetWindowDisplayAffinity(ctypes.c_void_p(root_hwnd), 0x1))
        except Exception:
            return False




