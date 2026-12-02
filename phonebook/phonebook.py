# -*- coding: utf-8 -*-
"""Телефонный справочник «PhoneBook Pro».
Графический интерфейс на Tkinter, JSON-хранилище контактов
и модуль простого обучения (классификатор категорий контактов).
"""
import json
import os
import math
import tkinter as tk
from tkinter import ttk, messagebox

APP_TITLE = "PhoneBook Pro"
DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "contacts.json")

CATEGORIES = ["Семья", "Работа", "Друзья", "Учёба", "Другое"]


# ------------------------- Модель данных -------------------------

class Contact:
    def __init__(self, name, phone, email="", category="Другое"):
        self.name = name
        self.phone = phone
        self.email = email
        self.category = category


def load_contacts():
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return [Contact(**c) for c in json.load(f)]


def save_contacts(contacts):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump([vars(c) for c in contacts], f, ensure_ascii=False, indent=2)


# --------------------- Обучение: наивный Байес ---------------------
# Классификатор по словам в имени/почте предсказывает категорию
# контакта. Обучается на текущей базе контактов.

class NaiveBayesCategory:
    """Простой мультиномиальный наивный байесовский классификатор."""

    def __init__(self):
        self.class_counts = {}   # категория -> число документов
        self.word_counts = {}    # категория -> {слово: частота}
        self.vocab = set()

    def _tokens(self, text):
        return [t.strip(".,@").lower() for t in text.split() if len(t.strip(".,@")) > 2]

    def train(self, samples):
        """samples: список (text, category)."""
        self.class_counts = {}
        self.word_counts = {}
        self.vocab = set()
        for text, cat in samples:
            self.class_counts[cat] = self.class_counts.get(cat, 0) + 1
            wc = self.word_counts.setdefault(cat, {})
            for w in self._tokens(text):
                wc[w] = wc.get(w, 0) + 1
                self.vocab.add(w)

    def predict(self, text):
        total_docs = sum(self.class_counts.values()) or 1
        best_cat, best_score = None, -math.inf
        for cat, n in self.class_counts.items():
            log_p = math.log((n + 1) / (total_docs + len(self.class_counts)))
            wc = self.word_counts.get(cat, {})
            denom = sum(wc.values()) + len(self.vocab)
            for w in self._tokens(text):
                log_p += math.log((wc.get(w, 0) + 1) / denom)
            if log_p > best_score:
                best_cat, best_score = cat, log_p
        return best_cat


# ------------------------- Интерфейс -------------------------

class PhoneBookApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        icon = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.ico")
        if os.path.exists(icon):
            self.iconbitmap(icon)
        self.geometry("760x480")
        self.minsize(640, 400)
        self.contacts = load_contacts()
        self.model = NaiveBayesCategory()
        self._build_ui()
        self.refresh()
        self._retrain()

    def _build_ui(self):
        # --- Панель поиска ---
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="Поиск:").pack(side="left")
        self.search_var = tk.StringVar()
        e = ttk.Entry(top, textvariable=self.search_var, width=30)
        e.pack(side="left", padx=6)
        e.bind("<KeyRelease>", lambda *_: self.refresh())
        ttk.Button(top, text="Обновить модель", command=self._retrain).pack(side="right")

        # --- Таблица ---
        cols = ("name", "phone", "email", "category")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=12)
        for c, t, w in zip(cols, ["Имя", "Телефон", "E-mail", "Категория"], [200, 140, 200, 100]):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w)
        self.tree.pack(fill="both", expand=True, padx=8)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        # --- Форма ---
        form = ttk.LabelFrame(self, text="Контакт", padding=8)
        form.pack(fill="x", padx=8, pady=8)
        self.v_name = tk.StringVar()
        self.v_phone = tk.StringVar()
        self.v_email = tk.StringVar()
        self.v_cat = tk.StringVar(value=CATEGORIES[-1])
        for i, (label, var) in enumerate([("Имя", self.v_name), ("Телефон", self.v_phone), ("E-mail", self.v_email)]):
            ttk.Label(form, text=label + ":").grid(row=0, column=i * 2, sticky="e")
            ttk.Entry(form, textvariable=var, width=22).grid(row=0, column=i * 2 + 1, padx=4)
        ttk.Label(form, text="Категория:").grid(row=1, column=0, sticky="e", pady=(6, 0))
        ttk.Combobox(form, textvariable=self.v_cat, values=CATEGORIES,
                     state="readonly", width=18).grid(row=1, column=1, sticky="w", pady=(6, 0))
        ttk.Button(form, text="Предсказать категорию",
                   command=self._predict).grid(row=1, column=2, padx=6, pady=(6, 0))

        btns = ttk.Frame(form)
        btns.grid(row=1, column=3, columnspan=3, pady=(6, 0))
        ttk.Button(btns, text="Добавить", command=self.add).pack(side="left", padx=3)
        ttk.Button(btns, text="Изменить", command=self.edit).pack(side="left", padx=3)
        ttk.Button(btns, text="Удалить", command=self.delete).pack(side="left", padx=3)
        ttk.Button(btns, text="Очистить", command=self.clear_form).pack(side="left", padx=3)

    # --- логика ---
    def _retrain(self):
        samples = [(f"{c.name} {c.email}", c.category) for c in self.contacts]
        if samples:
            self.model.train(samples)
            self._train_report = (len(samples), len(self.model.vocab))
            messagebox.showinfo(APP_TITLE,
                                f"Модель переобучена: {len(samples)} контактов, "
                                f"словарь — {len(self.model.vocab)} слов.")

    def _predict(self):
        if not self.model.class_counts:
            messagebox.showwarning(APP_TITLE, "Нет данных для обучения. Добавьте контакты.")
            return
        cat = self.model.predict(f"{self.v_name.get()} {self.v_email.get()}")
        self.v_cat.set(cat or CATEGORIES[-1])

    def refresh(self):
        q = self.search_var.get().lower()
        self.tree.delete(*self.tree.get_children())
        for i, c in enumerate(self.contacts):
            if q in c.name.lower() or q in c.phone or q in c.email.lower():
                self.tree.insert("", "end", iid=str(i),
                                 values=(c.name, c.phone, c.email, c.category))

    def _on_select(self, _evt):
        sel = self.tree.selection()
        if sel:
            c = self.contacts[int(sel[0])]
            self.v_name.set(c.name); self.v_phone.set(c.phone)
            self.v_email.set(c.email); self.v_cat.set(c.category)

    def clear_form(self):
        for v in (self.v_name, self.v_phone, self.v_email):
            v.set("")
        self.v_cat.set(CATEGORIES[-1])

    def add(self):
        name, phone = self.v_name.get().strip(), self.v_phone.get().strip()
        if not name or not phone:
            messagebox.showwarning(APP_TITLE, "Имя и телефон обязательны.")
            return
        self.contacts.append(Contact(name, phone, self.v_email.get().strip(), self.v_cat.get()))
        self._commit("Контакт добавлен.")

    def edit(self):
        sel = self.tree.selection()
        if not sel:
            return
        c = self.contacts[int(sel[0])]
        c.name, c.phone = self.v_name.get().strip(), self.v_phone.get().strip()
        c.email, c.category = self.v_email.get().strip(), self.v_cat.get()
        self._commit("Контакт обновлён.")

    def delete(self):
        sel = self.tree.selection()
        if sel and messagebox.askyesno(APP_TITLE, "Удалить выбранный контакт?"):
            del self.contacts[int(sel[0])]
            self._commit("Контакт удалён.")

    def _commit(self, msg):
        save_contacts(self.contacts)
        self.refresh()
        self.clear_form()
        self._retrain_silent()

    def _retrain_silent(self):
        samples = [(f"{c.name} {c.email}", c.category) for c in self.contacts]
        if samples:
            self.model.train(samples)


if __name__ == "__main__":
    app = PhoneBookApp()
    app.mainloop()
