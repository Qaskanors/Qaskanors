# -*- coding: utf-8 -*-
"""Единый телефонный справочник (задание №2).
GUI: таблица объединённых данных, комментарии из сообщений,
фильтры, статистика по возрасту и группам, проверка пола.
"""
import json
import os
import tkinter as tk
from tkinter import ttk, messagebox

BASE = os.path.dirname(os.path.abspath(__file__))

def load_json(name):
    with open(os.path.join(BASE, name), encoding="utf-8") as f:
        return json.load(f)


class DirectoryApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Единый телефонный справочник")
        self.geometry("1200x640")
        self.records = load_json("merged.json")
        self.stats = load_json("stats.json")
        self._build()
        self.refresh()

    # ---------- UI ----------
    def _build(self):
        top = ttk.Frame(self, padding=6)
        top.pack(fill="x")
        ttk.Label(top, text="Поиск:").pack(side="left")
        self.q = tk.StringVar()
        e = ttk.Entry(top, textvariable=self.q, width=30)
        e.pack(side="left", padx=5)
        e.bind("<KeyRelease>", lambda *_: self.refresh())
        ttk.Label(top, text="Группа:").pack(side="left", padx=(15, 0))
        self.f_group = tk.StringVar(value="Все")
        ttk.Combobox(top, textvariable=self.f_group, state="readonly", width=18,
                     values=["Все", "Мужчина", "Женщина", "Семейный аккаунт",
                             "Не определён", "Нет данных"]
                     ).pack(side="left", padx=5)
        self.f_group.trace_add("write", lambda *_: self.refresh())
        ttk.Label(top, text="Возраст:").pack(side="left", padx=(15, 0))
        self.f_age = tk.StringVar(value="Все")
        ttk.Combobox(top, textvariable=self.f_age, state="readonly", width=10,
                     values=["Все", "до 18", "18–24", "25–34", "35–44", "45–59",
                             "60+", "не указана"]).pack(side="left", padx=5)
        self.f_age.trace_add("write", lambda *_: self.refresh())
        ttk.Button(top, text="Только проблемные",
                   command=self.show_issues).pack(side="right", padx=4)
        ttk.Button(top, text="Статистика",
                   command=self.show_stats).pack(side="right")

        cols = ("id", "name", "phone", "birth", "age", "gender", "status", "group")
        heads = ["ID", "ФИО", "Телефон", "Дата рожд.", "Возраст", "Пол", "Пол (проверка)", "Группа"]
        widths = [60, 240, 130, 90, 90, 50, 110, 130]
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=18)
        for c, h, w in zip(cols, heads, widths):
            self.tree.heading(c, text=h)
            self.tree.column(c, width=w)
        self.tree.pack(fill="both", expand=True, padx=6, pady=4)
        self.tree.tag_configure("bad", background="#ffe0e0")
        self.tree.tag_configure("fixed", background="#e2f5d0")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        bottom = ttk.LabelFrame(self, text="Комментарий из сообщений пользователя", padding=6)
        bottom.pack(fill="x", padx=6, pady=4)
        self.comment = tk.Text(bottom, height=4, wrap="word", font=("Segoe UI", 10))
        self.comment.pack(fill="x")
        self.comment.configure(state="disabled")

    # ---------- логика ----------
    def refresh(self):
        q = self.q.get().lower()
        fg, fa = self.f_group.get(), self.f_age.get()
        self.tree.delete(*self.tree.get_children())
        for i, r in enumerate(self.records):
            if fg != "Все" and r["group"] != fg:
                continue
            age = r["age_group"].split(" (")[0]
            if fa != "Все" and age != fa:
                continue
            hay = " ".join(str(r.get(k) or "") for k in
                           ("ID", "name", "phone_norm", "comment")).lower()
            if q and q not in hay:
                continue
            tags = ()
            if r["phone_status"] != "ok" or r["group"] == "Нет данных":
                tags = ("bad",)
            elif r["gender_status"] in ("исправлен", "восстановлен"):
                tags = ("fixed",)
            self.tree.insert("", "end", iid=str(i), tags=tags, values=(
                r["ID"], r["name"] if str(r["name"]) != "None" else "— нет данных —",
                r["phone_norm"] or "—", (str(r["birth"] or "")[:10] or "—"),
                age, r["gender"] or (r["gender_guessed"] or "—"),
                r["gender_status"], r["group"]))

    def _on_select(self, _e):
        sel = self.tree.selection()
        self.comment.configure(state="normal")
        self.comment.delete("1.0", "end")
        if sel:
            txt = self.records[int(sel[0])]["comment"] or "— сообщений не найдено —"
            self.comment.insert("1.0", txt)
        self.comment.configure(state="disabled")

    def show_stats(self):
        w = tk.Toplevel(self)
        w.title("Статистика")
        w.geometry("560x460")
        txt = tk.Text(w, wrap="word", font=("Segoe UI", 11))
        txt.pack(fill="both", expand=True, padx=8, pady=8)
        s = self.stats
        lines = [
            f"Всего записей после объединения: {s['total']}",
            f"Записей без данных (только ID): {s['missing_rows']}",
            f"Дублирующихся ID в исходных файлах: {s['dup_ids']}",
            f"Телефон отсутствует: {s['phone_missing']}, некорректный: {s['phone_invalid']}",
            f"Комментариев из сообщений: {s['with_comments']}",
            f"Пол исправлен по отчеству: {s['gender_fixed']}, восстановлен: {s['gender_restored']}",
            "",
            "Классификация пользователей:",
        ]
        for k, v in s["by_gender_strict"].items():
            lines.append(f"  {k}: {v}")
        lines += ["", "Возрастные группы:"]
        for k, v in s["by_age"].items():
            lines.append(f"  {k}: {v}")
        txt.insert("1.0", "\n".join(lines))
        txt.configure(state="disabled")

    def show_issues(self):
        w = tk.Toplevel(self)
        w.title("Проблемные записи (проверки данных)")
        w.geometry("900x380")
        cols = ("id", "issue")
        tree = ttk.Treeview(w, columns=cols, show="headings")
        tree.heading("id", text="ID"); tree.column("id", width=80)
        tree.heading("issue", text="Проблема"); tree.column("issue", width=760)
        tree.pack(fill="both", expand=True, padx=6, pady=6)
        for r in self.records:
            issues = []
            if r["group"] == "Нет данных":
                issues.append("нет ФИО, пола и даты рождения")
            if r["phone_status"] == "отсутствует":
                issues.append("телефон отсутствует")
            elif r["phone_status"] == "некорректный":
                issues.append(f"некорректный телефон: {r['phone_norm']}")
            if r["gender_status"] == "исправлен":
                issues.append(f"пол исправлен: {r['gender_declared']} → {r['gender_guessed']}")
            if "сменил" in (r["comment"] or "").lower() or "удалить" in (r["comment"] or "").lower():
                issues.append("пользователь просит удалить/номер сменил владельца")
            for iss in issues:
                tree.insert("", "end", values=(r["ID"], iss))


if __name__ == "__main__":
    DirectoryApp().mainloop()
