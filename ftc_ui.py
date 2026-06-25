#!/usr/bin/env python3
"""
FTC Match Scout UI
Two views: all-matches table and per-match scouting detail.
Reads teams_opr.csv and match_predictions.csv.
"""

import csv
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
TEAMS_CSV  = SCRIPT_DIR / "teams_opr.csv"
MATCHES_CSV = SCRIPT_DIR / "match_predictions.csv"

# ── Palette ───────────────────────────────────────────────────────────────────
C = {
    "bg":        "#1e1e2e",
    "surface":   "#2a2a3e",
    "card":      "#313148",
    "border":    "#44446a",
    "text":      "#cdd6f4",
    "muted":     "#7f849c",
    "red_bg":    "#3d1a1a",
    "red_mid":   "#7f2d2d",
    "red_fg":    "#f38ba8",
    "red_score": "#f38ba8",
    "blue_bg":   "#1a1a3d",
    "blue_mid":  "#2d2d7f",
    "blue_fg":   "#89b4fa",
    "blue_score":"#89b4fa",
    "green":     "#a6e3a1",
    "yellow":    "#f9e2af",
    "accent":    "#cba6f7",
    "row_even":  "#252535",
    "row_odd":   "#2a2a3e",
    "sel":       "#45475a",
}


# ── Data loading ──────────────────────────────────────────────────────────────

def load_teams():
    teams = {}
    if not TEAMS_CSV.exists():
        return teams
    with open(TEAMS_CSV, newline="") as f:
        for row in csv.DictReader(f):
            try:
                num  = int(row["Team Number"])
                raw_name = (row.get("Team Name") or "").strip()
                name = raw_name if raw_name and raw_name != str(num) else None
                opr_raw = (row.get("Season OPR (avg totalPointsNp)") or "").strip()
                opr  = float(opr_raw) if opr_raw not in ("N/A", "") else None
                teams[num] = {"name": name, "opr": opr}
            except (ValueError, KeyError):
                pass
    return teams


def load_matches():
    matches = []
    if not MATCHES_CSV.exists():
        return matches
    with open(MATCHES_CSV, newline="") as f:
        for row in csv.DictReader(f):
            try:
                def safe_float(v):
                    try: return float(v)
                    except: return None
                matches.append({
                    "num":        int(row["Match #"]),
                    "day":        row["Day"],
                    "time":       row["Time"],
                    "r1":         int(row["Red 1"]),
                    "r2":         int(row["Red 2"]),
                    "b1":         int(row["Blue 1"]),
                    "b2":         int(row["Blue 2"]),
                    "red_score":  safe_float(row["Red Pred Score"]),
                    "blue_score": safe_float(row["Blue Pred Score"]),
                    "winner":     row["Predicted Winner"],
                    "margin":     safe_float(row["Margin"]),
                })
            except (ValueError, KeyError):
                pass
    return matches


# ── Helpers ───────────────────────────────────────────────────────────────────

def team_label(teams, num, short=False):
    t = teams.get(num)
    name = t["name"] if t and t["name"] else None
    if name:
        return f"{num}" if short else f"#{num}  {name}"
    return f"#{num}"


def opr_str(teams, num):
    t = teams.get(num)
    if t and t["opr"] is not None:
        return f"{t['opr']:.1f}"
    return "—"


# ── Main App ──────────────────────────────────────────────────────────────────

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("FTC Match Scout")
        self.geometry("1300x780")
        self.minsize(900, 600)
        self.configure(bg=C["bg"])

        self.teams   = {}
        self.matches = []
        self._notes  = {}          # match_num -> str

        _apply_ttk_theme(self)
        self._build_ui()
        self._load_and_refresh()

    # ── Layout ────────────────────────────────────────────────────────────────

    def _build_ui(self):
        # ── Top bar ──────────────────────────────────────────────────────────
        top = tk.Frame(self, bg=C["surface"], pady=6)
        top.pack(fill="x")

        tk.Label(top, text="FTC  Match Scout", bg=C["surface"], fg=C["accent"],
                 font=("Helvetica", 17, "bold")).pack(side="left", padx=16)

        btn_style = dict(bg=C["card"], fg=C["text"], relief="flat",
                         font=("Helvetica", 10), padx=10, pady=4,
                         activebackground=C["border"], activeforeground=C["text"],
                         cursor="hand2")

        tk.Button(top, text="⟳  Reload CSVs", command=self._load_and_refresh,
                  **btn_style).pack(side="right", padx=6)
        tk.Button(top, text="⚙  Re-fetch from FTCScout", command=self._refetch,
                  **btn_style).pack(side="right", padx=6)

        # ── Notebook ──────────────────────────────────────────────────────────
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=6, pady=6)

        self.tab_matches = tk.Frame(nb, bg=C["bg"])
        self.tab_detail  = tk.Frame(nb, bg=C["bg"])
        self.tab_teams   = tk.Frame(nb, bg=C["bg"])

        nb.add(self.tab_matches, text="  All Matches  ")
        nb.add(self.tab_detail,  text="  Match Detail  ")
        nb.add(self.tab_teams,   text="  Team Rankings  ")
        self.nb = nb

        self._build_matches_tab()
        self._build_detail_tab()
        self._build_teams_tab()

    # ── All Matches tab ───────────────────────────────────────────────────────

    def _build_matches_tab(self):
        # filter row
        bar = tk.Frame(self.tab_matches, bg=C["surface"], pady=5)
        bar.pack(fill="x")

        tk.Label(bar, text="Search:", bg=C["surface"], fg=C["muted"],
                 font=("Helvetica", 10)).pack(side="left", padx=(10, 4))
        self.filter_var = tk.StringVar()
        self.filter_var.trace_add("write", lambda *_: self._populate_match_tree())
        ent = tk.Entry(bar, textvariable=self.filter_var, width=22,
                       bg=C["card"], fg=C["text"], insertbackground=C["text"],
                       relief="flat", font=("Helvetica", 10))
        ent.pack(side="left", ipady=3)

        tk.Label(bar, text="Day:", bg=C["surface"], fg=C["muted"],
                 font=("Helvetica", 10)).pack(side="left", padx=(16, 4))
        self.day_var = tk.StringVar(value="All")
        day_cb = ttk.Combobox(bar, textvariable=self.day_var,
                               values=["All", "Saturday", "Sunday"],
                               state="readonly", width=10, style="Dark.TCombobox")
        day_cb.pack(side="left")
        day_cb.bind("<<ComboboxSelected>>", lambda _: self._populate_match_tree())

        tk.Label(bar, text="  Click a row to open Match Detail →",
                 bg=C["surface"], fg=C["muted"],
                 font=("Helvetica", 9, "italic")).pack(side="right", padx=12)

        # treeview
        cols = ("Match", "Day", "Time",
                "Red 1", "Red 2", "Blue 1", "Blue 2",
                "Red Pred", "Blue Pred", "Winner", "Margin")

        wrap = tk.Frame(self.tab_matches, bg=C["bg"])
        wrap.pack(fill="both", expand=True)

        self.mtree = ttk.Treeview(wrap, columns=cols, show="headings",
                                   selectmode="browse", style="Dark.Treeview")
        widths = [58, 78, 74, 190, 190, 190, 190, 86, 86, 72, 66]
        anchors= ["center","center","center","w","w","w","w","center","center","center","center"]
        for col, w, a in zip(cols, widths, anchors):
            self.mtree.heading(col, text=col)
            self.mtree.column(col, width=w, anchor=a, stretch=False)

        xsb = ttk.Scrollbar(wrap, orient="horizontal", command=self.mtree.xview)
        vsb = ttk.Scrollbar(wrap, orient="vertical",   command=self.mtree.yview)
        self.mtree.configure(xscrollcommand=xsb.set, yscrollcommand=vsb.set)

        self.mtree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        xsb.grid(row=1, column=0, sticky="ew")
        wrap.rowconfigure(0, weight=1)
        wrap.columnconfigure(0, weight=1)

        self.mtree.tag_configure("red_win",  background=C["red_bg"],  foreground=C["text"])
        self.mtree.tag_configure("blue_win", background=C["blue_bg"], foreground=C["text"])
        self.mtree.tag_configure("even",     background=C["row_even"],foreground=C["text"])
        self.mtree.tag_configure("odd",      background=C["row_odd"], foreground=C["text"])

        self.mtree.bind("<<TreeviewSelect>>", self._on_match_select)

    # ── Match Detail tab ──────────────────────────────────────────────────────

    def _build_detail_tab(self):
        canvas = tk.Canvas(self.tab_detail, bg=C["bg"], highlightthickness=0)
        vsb = ttk.Scrollbar(self.tab_detail, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        self.detail_inner = tk.Frame(canvas, bg=C["bg"])
        win_id = canvas.create_window((0, 0), window=self.detail_inner, anchor="nw")

        def _on_frame_cfg(e):
            canvas.configure(scrollregion=canvas.bbox("all"))
        def _on_canvas_cfg(e):
            canvas.itemconfig(win_id, width=e.width)

        self.detail_inner.bind("<Configure>", _on_frame_cfg)
        canvas.bind("<Configure>", _on_canvas_cfg)
        canvas.bind_all("<MouseWheel>",
                        lambda e: canvas.yview_scroll(-1*(e.delta//120), "units"))
        self._detail_canvas = canvas

        # placeholder
        tk.Label(self.detail_inner,
                 text="← Select a match from the All Matches tab",
                 font=("Helvetica", 14), bg=C["bg"], fg=C["muted"]).pack(pady=80)

    # ── Teams tab ─────────────────────────────────────────────────────────────

    def _build_teams_tab(self):
        cols = ("Rank", "Number", "Team Name", "OPR")
        wrap = tk.Frame(self.tab_teams, bg=C["bg"])
        wrap.pack(fill="both", expand=True)

        self.ttree = ttk.Treeview(wrap, columns=cols, show="headings",
                                   selectmode="browse", style="Dark.Treeview")
        widths = [60, 90, 400, 110]
        for col, w in zip(cols, widths):
            self.ttree.heading(col, text=col)
            self.ttree.column(col, width=w, anchor="center")
        self.ttree.column("Team Name", anchor="w")

        vsb = ttk.Scrollbar(wrap, orient="vertical", command=self.ttree.yview)
        self.ttree.configure(yscrollcommand=vsb.set)
        self.ttree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        wrap.rowconfigure(0, weight=1)
        wrap.columnconfigure(0, weight=1)

        self.ttree.tag_configure("even", background=C["row_even"], foreground=C["text"])
        self.ttree.tag_configure("odd",  background=C["row_odd"],  foreground=C["text"])

    # ── Data / populate ───────────────────────────────────────────────────────

    def _load_and_refresh(self):
        self.teams   = load_teams()
        self.matches = load_matches()
        self._populate_match_tree()
        self._populate_teams_tree()

    def _populate_match_tree(self):
        for item in self.mtree.get_children():
            self.mtree.delete(item)

        day_f  = self.day_var.get()    if hasattr(self, "day_var")    else "All"
        text_f = self.filter_var.get().lower() if hasattr(self, "filter_var") else ""

        row_idx = 0
        for m in self.matches:
            if day_f != "All" and m["day"] != day_f:
                continue

            r1_lbl = team_label(self.teams, m["r1"])
            r2_lbl = team_label(self.teams, m["r2"])
            b1_lbl = team_label(self.teams, m["b1"])
            b2_lbl = team_label(self.teams, m["b2"])

            if text_f and text_f not in " ".join(
                    [r1_lbl, r2_lbl, b1_lbl, b2_lbl, str(m["num"]), m["day"]]
            ).lower():
                continue

            red_s  = f"{m['red_score']:.1f}"  if m["red_score"]  else "N/A"
            blue_s = f"{m['blue_score']:.1f}" if m["blue_score"] else "N/A"
            margin = f"{m['margin']:.1f}"     if m["margin"]     else "—"
            winner = m["winner"] or "—"

            # tag: winner colour wins over even/odd
            if winner == "Red":
                tag = "red_win"
            elif winner == "Blue":
                tag = "blue_win"
            else:
                tag = "even" if row_idx % 2 == 0 else "odd"

            self.mtree.insert("", "end", iid=str(m["num"]),
                              values=(m["num"], m["day"], m["time"],
                                      r1_lbl, r2_lbl, b1_lbl, b2_lbl,
                                      red_s, blue_s, winner, margin),
                              tags=(tag,))
            row_idx += 1

    def _populate_teams_tree(self):
        for item in self.ttree.get_children():
            self.ttree.delete(item)

        sorted_teams = sorted(
            self.teams.items(),
            key=lambda kv: kv[1]["opr"] if kv[1]["opr"] is not None else -1,
            reverse=True,
        )
        for idx, (num, data) in enumerate(sorted_teams):
            rank = idx + 1
            name = data["name"] or f"#{num}"
            opr  = f"{data['opr']:.2f}" if data["opr"] is not None else "N/A"
            tag  = "even" if idx % 2 == 0 else "odd"
            self.ttree.insert("", "end", values=(rank, num, name, opr), tags=(tag,))

    # ── Match detail ──────────────────────────────────────────────────────────

    def _on_match_select(self, _event):
        sel = self.mtree.selection()
        if not sel:
            return
        match_num = int(sel[0])
        m = next((x for x in self.matches if x["num"] == match_num), None)
        if m:
            self._render_match_detail(m)
            self.nb.select(1)

    def _render_match_detail(self, m):
        # Save notes from any previous view
        if hasattr(self, "_notes_widget") and self._notes_widget:
            try:
                self._notes[self._current_match_num] = \
                    self._notes_widget.get("1.0", "end-1c")
            except Exception:
                pass
        self._current_match_num = m["num"]

        for w in self.detail_inner.winfo_children():
            w.destroy()
        self._notes_widget = None

        bg = C["bg"]

        # ── Match header ──────────────────────────────────────────────────────
        hdr = tk.Frame(self.detail_inner, bg=C["surface"], pady=12)
        hdr.pack(fill="x", padx=0)

        tk.Label(hdr, text=f"Match  #{m['num']}",
                 font=("Helvetica", 22, "bold"),
                 bg=C["surface"], fg=C["accent"]).pack(side="left", padx=20)
        tk.Label(hdr, text=f"{m['day']}  ·  {m['time']}",
                 font=("Helvetica", 13), bg=C["surface"], fg=C["muted"]).pack(side="left")

        # ── Alliance cards ────────────────────────────────────────────────────
        alliance_row = tk.Frame(self.detail_inner, bg=bg)
        alliance_row.pack(fill="x", padx=16, pady=14)
        alliance_row.columnconfigure(0, weight=1)
        alliance_row.columnconfigure(1, weight=0)
        alliance_row.columnconfigure(2, weight=1)

        self._alliance_card(alliance_row, m, "red",  col=0)
        self._vs_divider(alliance_row, col=1)
        self._alliance_card(alliance_row, m, "blue", col=2)

        # ── Prediction banner ─────────────────────────────────────────────────
        self._pred_banner(self.detail_inner, m)

        # ── Scouting notes ────────────────────────────────────────────────────
        notes_wrap = tk.LabelFrame(
            self.detail_inner, text="  Scouting Notes  ",
            bg=C["card"], fg=C["accent"],
            font=("Helvetica", 11, "bold"),
            padx=12, pady=10, bd=1, relief="groove"
        )
        notes_wrap.pack(fill="both", expand=True, padx=16, pady=(4, 16))

        note_txt = tk.Text(notes_wrap, height=7, bg=C["surface"],
                           fg=C["text"], insertbackground=C["text"],
                           font=("Helvetica", 11), wrap="word",
                           relief="flat", padx=6, pady=6)
        note_txt.pack(fill="both", expand=True)

        saved = self._notes.get(m["num"], "")
        if saved:
            note_txt.insert("1.0", saved)

        self._notes_widget = note_txt

    def _alliance_card(self, parent, m, side, col):
        is_red  = (side == "red")
        nums    = (m["r1"], m["r2"]) if is_red else (m["b1"], m["b2"])
        score   = m["red_score"]     if is_red else m["blue_score"]
        cbg     = C["red_bg"]        if is_red else C["blue_bg"]
        mid     = C["red_mid"]       if is_red else C["blue_mid"]
        fg      = C["red_fg"]        if is_red else C["blue_fg"]
        label   = "🔴  Red Alliance" if is_red else "🔵  Blue Alliance"

        card = tk.Frame(parent, bg=cbg, pady=12, padx=14,
                        relief="flat", bd=0)
        card.grid(row=0, column=col, sticky="nsew", padx=8)

        # Alliance header
        tk.Label(card, text=label, font=("Helvetica", 13, "bold"),
                 bg=cbg, fg=fg).pack(anchor="w", pady=(0, 10))

        # Separator
        tk.Frame(card, bg=mid, height=1).pack(fill="x", pady=(0, 10))

        # Team rows
        for num in nums:
            t    = self.teams.get(num, {})
            name = t.get("name") or f"Team {num}"
            opr  = opr_str(self.teams, num)

            row = tk.Frame(card, bg=cbg, pady=5)
            row.pack(fill="x")

            # Number badge
            badge = tk.Frame(row, bg=mid, padx=8, pady=3)
            badge.pack(side="left")
            tk.Label(badge, text=str(num), font=("Helvetica", 14, "bold"),
                     bg=mid, fg=fg).pack()

            info = tk.Frame(row, bg=cbg)
            info.pack(side="left", padx=10, fill="x", expand=True)
            tk.Label(info, text=name, font=("Helvetica", 12),
                     bg=cbg, fg=C["text"], anchor="w").pack(anchor="w")
            tk.Label(info, text=f"OPR: {opr}", font=("Helvetica", 10),
                     bg=cbg, fg=C["muted"], anchor="w").pack(anchor="w")

        # Score
        tk.Frame(card, bg=mid, height=1).pack(fill="x", pady=(12, 8))
        score_str = f"{score:.1f}" if score else "N/A"
        tk.Label(card, text=f"Predicted Score:  {score_str}",
                 font=("Helvetica", 13, "bold"), bg=cbg, fg=fg).pack(anchor="w")

    def _vs_divider(self, parent, col):
        vs = tk.Frame(parent, bg=C["bg"], width=40)
        vs.grid(row=0, column=col, sticky="ns")
        tk.Label(vs, text="VS", font=("Helvetica", 16, "bold"),
                 bg=C["bg"], fg=C["border"]).place(relx=0.5, rely=0.5, anchor="center")

    def _pred_banner(self, parent, m):
        if m["winner"] == "Red":
            bbg, fg = C["red_bg"], C["red_fg"]
        elif m["winner"] == "Blue":
            bbg, fg = C["blue_bg"], C["blue_fg"]
        else:
            bbg, fg = C["card"], C["muted"]

        banner = tk.Frame(parent, bg=bbg, pady=10, padx=20)
        banner.pack(fill="x", padx=16, pady=(0, 10))

        margin_str = f"{m['margin']:.1f} pts" if m["margin"] else "—"
        tk.Label(banner,
                 text=f"Predicted Winner:  {m['winner']} Alliance   ·   Margin: {margin_str}",
                 font=("Helvetica", 13, "bold"), bg=bbg, fg=fg).pack()

    # ── Refresh / re-fetch ────────────────────────────────────────────────────

    def _refetch(self):
        ok = messagebox.askyesno(
            "Re-fetch from FTCScout",
            "Run ftc_gen.py to fetch fresh OPR data?\n"
            "This can take a minute or two.",
        )
        if ok:
            try:
                subprocess.Popen(["python3", str(SCRIPT_DIR / "ftc_gen.py")],
                                 cwd=str(SCRIPT_DIR))
                messagebox.showinfo("Started",
                    "Fetch running in background.\n"
                    "Click 'Reload CSVs' once it finishes.")
            except Exception as e:
                messagebox.showerror("Error", str(e))


# ── TTK dark theme ────────────────────────────────────────────────────────────

def _apply_ttk_theme(root):
    style = ttk.Style(root)
    style.theme_use("default")

    style.configure("Dark.Treeview",
                    background=C["row_even"],
                    foreground=C["text"],
                    fieldbackground=C["row_even"],
                    rowheight=30,
                    font=("Helvetica", 10))
    style.configure("Dark.Treeview.Heading",
                    background=C["surface"],
                    foreground=C["accent"],
                    font=("Helvetica", 10, "bold"),
                    relief="flat")
    style.map("Dark.Treeview",
              background=[("selected", C["sel"])],
              foreground=[("selected", C["text"])])
    style.map("Dark.Treeview.Heading",
              background=[("active", C["border"])])

    style.configure("TNotebook",
                    background=C["bg"],
                    borderwidth=0,
                    tabmargins=[2, 4, 0, 0])
    style.configure("TNotebook.Tab",
                    background=C["surface"],
                    foreground=C["muted"],
                    font=("Helvetica", 10),
                    padding=[14, 6])
    style.map("TNotebook.Tab",
              background=[("selected", C["card"])],
              foreground=[("selected", C["accent"])])

    style.configure("TScrollbar",
                    background=C["card"],
                    troughcolor=C["bg"],
                    arrowcolor=C["muted"],
                    borderwidth=0)

    style.configure("Dark.TCombobox",
                    fieldbackground=C["card"],
                    background=C["card"],
                    foreground=C["text"],
                    selectbackground=C["sel"],
                    selectforeground=C["text"])
    style.map("Dark.TCombobox",
              fieldbackground=[("readonly", C["card"])],
              foreground=[("readonly", C["text"])])


# ── Entry ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = App()
    app.mainloop()
