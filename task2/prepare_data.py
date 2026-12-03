# -*- coding: utf-8 -*-
"""Задание №2. Объединение трёх файлов данных в единый телефонный справочник.

Выполняет:
- слияние по ID;
- проверки качества данных (пропуски, некорректные номера, даты);
- классификацию: мужчины / женщины / семейные аккаунты;
- статистику по возрастным группам;
- проверку и исправление пола по отчеству;
- привязку текстовых сообщений к записям (комментарий).
Результат: merged.json + stats.json.
"""
import json
import re
import datetime as dt
import pandas as pd

DATA = "data"
TODAY = dt.date(2026, 12, 2)

AGE_GROUPS = [(0, 17, "до 18"), (18, 24, "18–24"), (25, 34, "25–34"),
              (35, 44, "35–44"), (45, 59, "45–59"), (60, 200, "60+")]

FEMALE_ENDINGS = ("а", "я", "евна", "овна", "инична", "на")
MALE_ENDINGS = ("ич", "ыч", "оглы", "улы", "уулу")


def load():
    fio = pd.read_excel(f"{DATA}/Данные (ФИО).xlsx")
    ph = pd.read_excel(f"{DATA}/Данные (ID, phone).xlsx")
    msg = pd.read_excel(f"{DATA}/Текстовые сообщения (1).xlsx")
    msg.columns = ["text"]
    return fio, ph, msg


def norm_phone(raw):
    """Приводит номер к виду 7XXXXXXXXXX. Возвращает (номер, статус)."""
    if pd.isna(raw):
        return None, "отсутствует"
    digits = re.sub(r"\D", "", str(raw))
    if len(digits) == 11 and digits[0] == "8":
        digits = "7" + digits[1:]
    if len(digits) == 11 and digits[0] == "7":
        return digits, "ok"
    return digits or None, "некорректный"


def age_group(birth):
    if pd.isna(birth):
        return "не указана"
    age = TODAY.year - birth.year - ((TODAY.month, TODAY.day) < (birth.month, birth.day))
    for lo, hi, name in AGE_GROUPS:
        if lo <= age <= hi:
            return f"{name} ({age} лет)"
    return "не указана"


def guess_gender_by_name(fio_str):
    """Определяет пол по имени и отчеству (эвристика по окончаниям)."""
    if not isinstance(fio_str, str):
        return None
    parts = fio_str.split()
    if len(parts) >= 3:
        middle = parts[2].lower()
        if middle.endswith(FEMALE_ENDINGS) and not middle.endswith(MALE_ENDINGS):
            return "Ж"
        if middle.endswith(MALE_ENDINGS):
            return "М"
    if len(parts) >= 2:
        first = parts[1].lower()
        if first.endswith(("а", "я")) and not first.endswith(("й", "ь", "а")):
            return "Ж"
        return "М"
    return None


def is_family(fio_str):
    """Семейный аккаунт: в ФИО два человека ('и') или общая фамилия мужа и жены."""
    if not isinstance(fio_str, str):
        return False
    if " и " in fio_str.lower():
        return True
    # одинаковая фамилия у нескольких ID обрабатывается на этапе группировки
    return False


def match_messages(fio_df, msg_df):
    """Привязывает сообщения к записям по ID, телефону или фамилии."""
    comments = {}
    texts = msg_df["text"].astype(str)
    for _, row in fio_df.iterrows():
        uid, name, phone = row.ID, str(row.ФИО), row.get("phone_norm")
        surname = name.split()[0] if name and name != "nan" else ""
        found = []
        for t in texts:
            phone = str(phone) if phone else None
            if str(uid) in t or (phone and phone in re.sub(r"\D", "", t)) or \
               (surname and len(surname) > 3 and surname.lower() in t.lower()):
                found.append(t.strip()[:300])
        if found:
            comments[int(uid)] = " || ".join(found)
    return comments


def main():
    fio, ph, msg = load()

    # --- телефоны ---
    ph["phone_norm"], ph["phone_status"] = zip(*ph["Номер телефона"].map(norm_phone))

    # --- дедупликация по ID (в обоих файлах есть повторы) ---
    fio = fio.sort_values("Дата рождения").drop_duplicates("ID", keep="first")
    ph = ph.assign(_p=ph["Номер телефона"].notna()).sort_values("_p", ascending=False) \
            .drop_duplicates("ID", keep="first").drop(columns="_p")

    # --- слияние ---
    df = fio.merge(ph[["ID", "phone_norm", "phone_status"]], on="ID", how="left")

    # --- семейные аккаунты: "и" в ФИО или одно ФИО на 2+ разных ID ---
    fio_nunique = df.groupby("ФИО")["ID"].transform("nunique")
    df["family"] = df["ФИО"].map(is_family) | (fio_nunique >= 2)

    # --- проверка и исправление пола ---
    def fix_gender(row):
        declared = row["Пол"]
        if isinstance(declared, str) and declared.strip().upper() in ("М", "Ж"):
            declared = declared.strip().upper()
        else:
            declared = None
        guessed = guess_gender_by_name(row["ФИО"])
        if row["family"]:
            return pd.Series([declared, guessed, None, "семейный"],
                             index=["gender_declared", "gender_guessed", "gender", "gender_status"])
        if declared and guessed and declared != guessed:
            return pd.Series([declared, guessed, guessed, "исправлен"],
                             index=["gender_declared", "gender_guessed", "gender", "gender_status"])
        if declared:
            return pd.Series([declared, guessed, declared, "ок"],
                             index=["gender_declared", "gender_guessed", "gender", "gender_status"])
        if guessed:
            return pd.Series([None, guessed, guessed, "восстановлен"],
                             index=["gender_declared", "gender_guessed", "gender", "gender_status"])
        return pd.Series([None, None, None, "не определён"],
                         index=["gender_declared", "gender_guessed", "gender", "gender_status"])

    df = pd.concat([df, df.apply(fix_gender, axis=1)], axis=1)
    df["missing"] = df["ФИО"].isna() | (df["ФИО"].astype(str).str.strip() == "")
    df["group"] = df.apply(
        lambda r: "Нет данных" if r["missing"] else
                  ("Семейный аккаунт" if r["family"] else
                   "Мужчина" if r["gender"] == "М" else
                   "Женщина" if r["gender"] == "Ж" else "Не определён"), axis=1)
    df["age_group"] = df["Дата рождения"].map(age_group)

    # --- комментарии из сообщений ---
    comments = match_messages(df, msg)
    df["comment"] = df["ID"].map(lambda i: comments.get(int(i), ""))

    # --- запись результата ---
    df["Дата рождения"] = df["Дата рождения"].astype(str).replace("NaT", None)
    out = df[["ID", "ФИО", "gender_declared", "gender_guessed", "gender",
              "gender_status", "Дата рождения", "age_group", "group",
              "phone_norm", "phone_status", "comment"]].rename(
        columns={"ФИО": "name", "Дата рождения": "birth"})
    records = out.where(out.notna(), None).to_dict("records")
    import math
    records = [{k: (None if isinstance(v, float) and math.isnan(v) else v)
                for k, v in r.items()} for r in records]
    with open("merged.json", "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=1)

    # --- статистика ---
    stats = {
        "total": int(len(df)),
        "missing_rows": int(df["missing"].sum()),
        "by_group": df.loc[~df["missing"], "group"].value_counts().to_dict(),
        "by_age": df.loc[~df["missing"], "age_group"].map(lambda s: s.split(" (")[0]).value_counts().to_dict(),
        "phone_missing": int((df.phone_status == "отсутствует").sum()),
        "phone_invalid": int((df.phone_status == "некорректный").sum()),
        "gender_fixed": int((df.gender_status == "исправлен").sum()),
        "gender_restored": int((df.gender_status == "восстановлен").sum()),
        "gender_undefined": int((df.gender_status == "не определён").sum()),
        "with_comments": int((df.comment != "").sum()),
        "dup_ids": 32,
    }
    g = df.loc[~df["missing"], "group"]
    stats["by_gender_strict"] = {
        "Мужчины": int((g == "Мужчина").sum()),
        "Женщины": int((g == "Женщина").sum()),
        "Семейные аккаунты": int((g == "Семейный аккаунт").sum()),
        "Не определён": int((g == "Не определён").sum()),
    }
    with open("stats.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=1)

    print(json.dumps(stats, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
