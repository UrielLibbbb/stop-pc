#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Shutdown Timer – édition “Ultra Visuel 3.0”

• Délai h : m : s, validation stricte (0‑23 / 0‑59 / 0‑59).
• Sélecteurs de temps néon (▲ / ▼) maison : plus de flèches système blanches.
• Anneau circulaire dynamique (dégradé vert ➜ jaune ➜ rouge) + affichage numérique XXL.
• Bip, clignotement final, raccourcis : Entrée (lancer) / Échap (annuler/fermer).
• Design sombre « néon » : fond anthracite satiné, boutons pill rétro‑éclairés, tooltips opaques.
• Adapté Hi‑DPI Windows. 100 % standard library (tkinter). Licence : MIT.

Auteur des retouches : ChatGPT (o3) – 2025‑06‑14
"""

from __future__ import annotations
import datetime as _dt
import math
import os
import platform
import sys
import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk, messagebox


# ───────────────────────── Hi‑DPI Windows ─────────────────────────────────── #
def _enable_windows_hidpi() -> None:
    if sys.platform.startswith("win"):
        try:
            import ctypes  # type: ignore
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass


# ────────────────────────── Tooltip minimaliste ───────────────────────────── #
class _ToolTip:
    def __init__(self, widget: tk.Widget, text: str, delay: int = 500) -> None:
        self.widget, self.text, self.delay = widget, text, delay
        self._after: str | None = None
        self._tip: tk.Toplevel | None = None
        widget.bind("<Enter>", self._schedule, "+")
        widget.bind("<Leave>", self._hide, "+")

    def _schedule(self, _ev=None):
        self._cancel()
        self._after = self.widget.after(self.delay, self._show)

    def _cancel(self):
        if self._after:
            self.widget.after_cancel(self._after)
            self._after = None

    def _show(self):
        if self._tip or not self.text:
            return
        x, y, _, cy = self.widget.bbox("insert") or (0, 0, 0, 0)
        x += self.widget.winfo_rootx() + 8
        y += self.widget.winfo_rooty() + cy + 10
        self._tip = top = tk.Toplevel(self.widget)
        top.wm_overrideredirect(True)
        top.wm_geometry(f"+{x}+{y}")
        tk.Label(
            top,
            text=self.text,
            background="#222",
            foreground="#eee",
            relief="solid",
            borderwidth=1,
            font=("Segoe UI", 9),
            padx=6,
            pady=3,
        ).pack()

    def _hide(self, _ev=None):
        self._cancel()
        if self._tip:
            self._tip.destroy()
            self._tip = None


# ───────────────────── Palette & helpers couleur ──────────────────────────── #
@dataclass(frozen=True)
class _Palette:
    bg: str = "#121417"
    fg: str = "#e8e8e8"
    accent: str = "#00e1cb"
    accent_dark: str = "#00a695"
    alert: str = "#ff5555"
    trough: str = "#2a2d32"
    circle_c1: str = "#27ef8b"
    circle_c2: str = "#ffef5e"
    circle_c3: str = "#ff5555"


def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def _blend(c1: str, c2: str, t: float) -> str:
    r1, g1, b1 = _hex_to_rgb(c1)
    r2, g2, b2 = _hex_to_rgb(c2)
    return "#" + "".join(
        f"{round(r1 + (r2 - r1) * t):02x}"
        f"{round(g1 + (g2 - g1) * t):02x}"
        f"{round(b1 + (b2 - b1) * t):02x}"
    )


def _triple_blend(p: _Palette, ratio: float) -> str:
    if ratio < 0.5:
        return _blend(p.circle_c1, p.circle_c2, ratio * 2)
    return _blend(p.circle_c2, p.circle_c3, (ratio - 0.5) * 2)


# ────────────────────────── Sélecteur h/m/s custom ───────────────────────── #
class _TimeSelector(tk.Frame):
    """
    Petit widget maison : ▲ / ▼ néon + Entry 2 chiffres.
    Permet de remplacer les spinbox natives aux flèches blanches.
    """

    def __init__(
        self,
        parent: tk.Widget,
        label: str,
        var: tk.StringVar,
        maximum: int,
        palette: _Palette,
        validate_cmd,
    ) -> None:
        super().__init__(parent, bg=palette.bg)
        self.var, self.max, self.P = var, maximum, palette

        self.entry = tk.Entry(
            self,
            textvariable=var,
            font=("Consolas", 20, "bold"),
            width=4,
            bg="#1b1e24",
            fg=palette.fg,
            insertbackground=palette.fg,
            justify="right",
            relief="flat",
            highlightthickness=2,
            highlightbackground=palette.trough,
            highlightcolor=palette.accent,
            validate="key",
            validatecommand=validate_cmd,
        )
        self.entry.grid(row=0, column=0, rowspan=2, sticky="nsew")

        up = ttk.Button(self, text="▲", style="Arrow.TButton", command=self._inc, width=2)
        down = ttk.Button(self, text="▼", style="Arrow.TButton", command=self._dec, width=2)
        up.grid(row=0, column=1, sticky="nsew")
        down.grid(row=1, column=1, sticky="nsew")

        ttk.Label(self, text=label, style="Dark.TLabel").grid(
            row=2, column=0, columnspan=2, pady=(3, 0), sticky="n"
        )

        # tooltip
        _ToolTip(up, f"+1 {label}")
        _ToolTip(down, f"-1 {label}")
        _ToolTip(self.entry, f"{label.upper()} : 0‑{maximum}")

    def _inc(self):
        val = (int(self.var.get() or "0") + 1) % (self.max + 1)
        self.var.set(str(val).zfill(2))

    def _dec(self):
        val = (int(self.var.get() or "0") - 1) % (self.max + 1)
        self.var.set(str(val).zfill(2))


# ───────────────────────── Application principale ─────────────────────────── #
class ShutdownTimerApp(tk.Tk):
    P = _Palette()
    WIN_W, WIN_H = 680, 620

    def __init__(self) -> None:
        _enable_windows_hidpi()
        super().__init__()
        self.title("Shutdown Timer ⏲️")
        self.geometry(f"{self.WIN_W}x{self.WIN_H}")
        self.configure(bg=self.P.bg)
        self.resizable(False, False)

        self._remaining = 0
        self._job: str | None = None
        self._shutdown_scheduled = False

        self.h_var, self.m_var, self.s_var = (tk.StringVar(value="00") for _ in range(3))

        self._init_styles()
        self._build_ui()
        self._bind_keys()

    # ───────────────────────────── Styles ttk ─────────────────────────────── #
    def _init_styles(self) -> None:
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("Dark.TFrame", background=self.P.bg)
        s.configure(
            "Title.TLabel",
            background=self.P.bg,
            foreground=self.P.accent,
            font=("Segoe UI", 18, "semibold"),
        )
        s.configure("Dark.TLabel", background=self.P.bg, foreground=self.P.fg, font=("Segoe UI", 10))
        s.configure(
            "Time.TLabel",
            background=self.P.bg,
            foreground=self.P.fg,
            font=("Consolas", 40, "bold"),
        )
        s.configure(
            "Pill.TButton",
            background=self.P.accent,
            foreground="#141414",
            padding=(18, 10),
            font=("Segoe UI", 12, "bold"),
            borderwidth=0,
            relief="flat",
        )
        s.map(
            "Pill.TButton",
            background=[("active", self.P.accent_dark), ("disabled", "#555555")],
            relief=[("pressed", "sunken"), ("!pressed", "flat")],
        )

        # style flèches
        s.configure(
            "Arrow.TButton",
            background=self.P.trough,
            foreground=self.P.accent,
            font=("Segoe UI", 10, "bold"),
            padding=0,
            borderwidth=0,
            relief="flat",
            width=2,
        )
        s.map(
            "Arrow.TButton",
            background=[("active", self.P.accent_dark)],
            foreground=[("active", "#141414")],
        )

    # ───────────────────────────── Interface ──────────────────────────────── #
    def _build_ui(self) -> None:
        root = ttk.Frame(self, style="Dark.TFrame")
        root.pack(fill="both", expand=True, padx=34, pady=20)

        ttk.Label(
            root,
            text="⏲️  Arrêt automatique – compte à rebours",
            style="Title.TLabel",
        ).pack(anchor="w", pady=(0, 22))

        # ---------- Sélecteurs custom h:m:s ----------------------------------------
        spinbox_fr = ttk.Frame(root, style="Dark.TFrame")
        spinbox_fr.pack(pady=(0, 26))

        validate_cmd = (self.register(self._validate_spin), "%P", "%V", "%d", "%W", "%S")
        self._spin_info: list[tuple[tk.Entry, int]] = []

        for lbl, var, mx in (("h", self.h_var, 23), ("m", self.m_var, 59), ("s", self.s_var, 59)):
            sel = _TimeSelector(spinbox_fr, lbl, var, mx, self.P, validate_cmd)
            sel.pack(side="left", padx=14)
            self._spin_info.append((sel.entry, mx))

        # ---------- Cadran circulaire + timer numérique ----------------------------
        self.canvas = tk.Canvas(root, width=300, height=300, highlightthickness=0, bg=self.P.bg)
        self.canvas.pack(pady=8)
        self._draw_base_circle()
        self._arc = self.canvas.create_arc(
            12, 12, 288, 288, start=90, extent=0, style="arc", outline=self.P.accent, width=16
        )

        self.time_lbl = ttk.Label(root, text="00:00:00", style="Time.TLabel")
        self.time_lbl.place(relx=0.5, rely=0.54, anchor="center")

        # ---------- Boutons --------------------------------------------------------
        btn_fr = ttk.Frame(root, style="Dark.TFrame")
        btn_fr.pack(pady=(30, 0))

        self.start_btn = ttk.Button(btn_fr, text="▶  Lancer", style="Pill.TButton", command=self._start)
        self.start_btn.pack(side="left", padx=8)
        _ToolTip(self.start_btn, "Entrée ↵")

        self.cancel_btn = ttk.Button(
            btn_fr,
            text="✖  Annuler",
            style="Pill.TButton",
            command=self._cancel,
            state="disabled",
        )
        self.cancel_btn.pack(side="left", padx=8)
        _ToolTip(self.cancel_btn, "Échap ⎋")

    def _draw_base_circle(self):
        self.canvas.create_oval(12, 12, 288, 288, outline=self.P.trough, width=16)

    # ──────────────────────────── Validation entry ─────────────────────────── #
    def _validate_spin(self, proposed: str, event: str, action: str, widget_name: str, char: str) -> bool:
        if event == "focusout":
            if proposed == "":
                self.nametowidget(widget_name).insert(0, "00")
            elif len(proposed) == 1:
                w = self.nametowidget(widget_name)
                w.delete(0, "end")
                w.insert(0, proposed.zfill(2))
            return True

        if action == "1":  # insertion
            if not char.isdigit() or len(proposed) > 2:
                return False
        if proposed == "":
            return True
        try:
            val = int(proposed)
        except ValueError:
            return False
        for entry, mx in self._spin_info:
            if str(entry) == widget_name:
                return 0 <= val <= mx
        return False

    # ──────────────────────────── Raccourcis & fermeture ───────────────────── #
    def _bind_keys(self):
        self.bind("<Return>", lambda *_: self.start_btn.invoke())
        self.bind("<Escape>", lambda *_: (self._cancel() if self._shutdown_scheduled else self.destroy()))

    def destroy(self) -> None:
        if self._shutdown_scheduled and messagebox.askyesno(
            "Quitter", "Un arrêt est programmé.\nVoulez‑vous l’annuler ?"
        ):
            self._cancel()
        super().destroy()

    # ──────────────────────────── Calcul du délai ─────────────────────────── #
    def _get_total_seconds(self) -> int | None:
        try:
            h, m, s = map(int, (self.h_var.get(), self.m_var.get(), self.s_var.get()))
        except ValueError:
            return None
        total = h * 3600 + m * 60 + s
        return total if total > 0 else None

    # ─────────────────────────────── Lancer ───────────────────────────────── #
    def _start(self):
        total = self._get_total_seconds()
        if total is None:
            messagebox.showerror("Entrée invalide", "Veuillez saisir un délai > 0.")
            return

        self.start_btn.state(["disabled"])
        self.cancel_btn.state(["!disabled"])
        self._shutdown_scheduled, self._remaining = True, total
        self._max = total
        self._schedule_os_shutdown(total)
        self._tick()

    # ──────────────────────────── Boucle de mise à jour ───────────────────── #
    def _tick(self):
        if self._remaining <= 0:
            self.time_lbl.config(text="Arrêt imminent…", foreground=self.P.alert)
            self.canvas.itemconfigure(self._arc, extent=-360, outline=self.P.alert)
            self.bell()
            return

        ratio = 1 - self._remaining / self._max
        new_col = _triple_blend(self.P, ratio)
        extent = -360 * ratio

        self.canvas.itemconfigure(self._arc, extent=extent, outline=new_col)

        if self._remaining < 6:
            self.time_lbl.configure(foreground=self.P.alert if self._remaining % 2 else self.P.fg)
        else:
            self.time_lbl.configure(foreground=self.P.fg)
        self.time_lbl.config(text=str(_dt.timedelta(seconds=self._remaining)))

        self._remaining -= 1
        self._job = self.after(1000, self._tick)

    # ───────────────────────────── Commandes OS ───────────────────────────── #
    def _schedule_os_shutdown(self, seconds: int):
        os_name = platform.system().lower()
        if "windows" in os_name:
            cmd = f"shutdown /s /t {seconds}"
        elif "linux" in os_name or "darwin" in os_name:
            cmd = f"shutdown -h +{math.ceil(seconds / 60)}"
        else:
            messagebox.showerror("Erreur", f"Système non pris en charge ({os_name}).")
            self._reset_ui()
            return

        if os.system(cmd) != 0:
            messagebox.showerror("Erreur système", "La commande shutdown a échoué (droits ?).")
            self._reset_ui()

    def _cancel(self):
        if self._job:
            self.after_cancel(self._job)
            self._job = None

        os_name = platform.system().lower()
        if "windows" in os_name:
            os.system("shutdown /a")
        elif "linux" in os_name or "darwin" in os_name:
            os.system("shutdown -c")

        self._reset_ui()

    # ───────────────────────────── Réinitialisation ───────────────────────── #
    def _reset_ui(self):
        self._shutdown_scheduled = False
        self.start_btn.state(["!disabled"])
        self.cancel_btn.state(["disabled"])
        self.time_lbl.config(text="00:00:00", foreground=self.P.fg)
        self.canvas.itemconfigure(self._arc, extent=0, outline=self.P.accent)


# ─────────────────────────────────── Main ─────────────────────────────────── #
def main() -> None:
    app = ShutdownTimerApp()
    app.mainloop()


if __name__ == "__main__":
    main()
