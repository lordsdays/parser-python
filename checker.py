import threading
import re
import requests

try:
    import customtkinter as ctk
except ImportError:
    raise SystemExit("Не установлена библиотека customtkinter.\n"
                     "Выполните в PowerShell:\n"
                     "  pip install requests customtkinter dnspython")

try:
    import dns.resolver
    HAS_DNS = True
except ImportError:
    HAS_DNS = False

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
}
TIMEOUT = 10

GENERIC_SITES = {
    "GitHub":    "https://github.com/{n}",
    "Telegram":  "https://t.me/{n}",
    "Reddit":    "https://www.reddit.com/user/{n}",
    "Twitch":    "https://www.twitch.tv/{n}",
    "TikTok":    "https://www.tiktok.com/@{n}",
    "YouTube":   "https://www.youtube.com/@{n}",
    "Instagram": "https://www.instagram.com/{n}/",
    "X (Twitter)": "https://x.com/{n}",
    "Pastebin":  "https://pastebin.com/u/{n}",
    "SoundCloud": "https://soundcloud.com/{n}",
}

def nick_generic(url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=TIMEOUT,
                         allow_redirects=False)
    except requests.RequestException:
        return "ОШИБКА СЕТИ", "err"
    if r.status_code in (404, 410):
        return "СВОБОДЕН", "ok"
    if r.status_code == 200:
        return "ЗАНЯТ", "err"
    return f"НЕИЗВЕСТНО (код {r.status_code})", "warn"

def nick_steam(nick):
    try:
        r = requests.get(f"https://steamcommunity.com/id/{nick}?xml=1",
                         headers=HEADERS, timeout=TIMEOUT)
    except requests.RequestException:
        return "ОШИБКА СЕТИ", "err"
    if r.status_code == 200 and "<error>" in r.text:
        return "СВОБОДЕН", "ok"
    if r.status_code == 200 and "<profile>" in r.text:
        return "ЗАНЯТ", "err"
    return "НЕИЗВЕСТНО", "warn"

def nick_minecraft(nick):
    try:
        r = requests.get(
            f"https://api.mojang.com/users/profiles/minecraft/{nick}",
            headers=HEADERS, timeout=TIMEOUT)
    except requests.RequestException:
        return "ОШИБКА СЕТИ", "err"
    if r.status_code == 204:
        return "СВОБОДЕН", "ok"
    if r.status_code == 200:
        return "ЗАНЯТ", "err"
    return f"НЕИЗВЕСТНО (код {r.status_code})", "warn"

def nick_discord(nick):
    try:
        r = requests.post(
            "https://discord.com/api/v9/unique-username/username-attempt-unauthed",
            json={"username": nick}, headers=HEADERS, timeout=TIMEOUT)
        if r.status_code == 200 and "taken" in r.json():
            taken = r.json()["taken"]
            return ("ЗАНЯТ" if taken else "СВОБОДЕН"), ("err" if taken else "ok")
    except (requests.RequestException, ValueError):
        pass
    return "НЕИЗВЕСТНО", "warn"

def check_nick(site, nick):
    if site == "Steam":
        return nick_steam(nick)
    if site == "Minecraft":
        return nick_minecraft(nick)
    if site == "Discord":
        return nick_discord(nick)
    return nick_generic(GENERIC_SITES[site].format(n=nick))

ALL_NICK_SITES = {**GENERIC_SITES, "Steam": None, "Minecraft": None, "Discord": None}

EMAIL_RE = re.compile(r"^[\w.+\-]+@[\w\-]+(\.[\w\-]+)+$")

def email_format(email):
    ok = EMAIL_RE.match(email) is not None
    return ("КОРРЕКТЕН" if ok else "НЕВЕРНЫЙ ФОРМАТ"), ("ok" if ok else "err")

def email_domain(domain):
    if not HAS_DNS:
        return "нужен dnspython", "warn"
    try:
        dns.resolver.resolve(domain, "MX")
        return "ПРИНИМАЕТ ПОЧТУ", "ok"
    except dns.resolver.NXDOMAIN:
        return "ДОМЕН НЕ СУЩЕСТВУЕТ", "err"
    except Exception:
        try:
            dns.resolver.resolve(domain, "A")
            return "ДОМЕН ЕСТЬ, MX НЕ ЗАДАН", "warn"
        except Exception:
            return "ДОМЕН НЕ СУЩЕСТВУЕТ", "err"

def email_gmail(email):
    try:
        r = requests.get("https://mail.google.com/mail/gxlu",
                         params={"email": email},
                         headers=HEADERS, timeout=TIMEOUT)
        taken = r.cookies.get("COMPASS") is not None
        return ("ЗАНЯТ" if taken else "СВОБОДЕН"), ("err" if taken else "ok")
    except requests.RequestException:
        return "НЕИЗВЕСТНО", "warn"

def email_mailru(email):
    try:
        r = requests.get("https://account.mail.ru/api/v1/user/exists",
                         params={"email": email},
                         headers=HEADERS, timeout=TIMEOUT)
        exists = r.json().get("body", {}).get("exists")
        if exists is not None:
            return ("ЗАНЯТ" if exists else "СВОБОДЕН"), ("err" if exists else "ok")
    except (requests.RequestException, ValueError):
        pass
    return "НЕИЗВЕСТНО", "warn"


FONT = ("Segoe UI", 13)
FONT_BOLD = ("Segoe UI Semibold", 16)
FONT_SMALL = ("Segoe UI", 11)

def enable_mica(window):
    try:
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        val = ctypes.c_int(2)  # Mica
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(val), 4)
        window.configure(fg_color="#202124")
    except Exception:
        pass

class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.title("Проверка ников и почты")
        self.geometry("520x600")
        self.resizable(False, False)
        enable_mica(self)

        self.tabs = ctk.CTkTabview(self, fg_color="#26262b", corner_radius=20,
            segmented_button_selected_color="#8ab4f8",
            segmented_button_selected_hover_color="#6ea0f0")
        self.tabs.pack(fill="both", expand=True, padx=14, pady=14)
        self.tabs.add("Ники")
        self.tabs.add("Почта")

        self._build_nick_tab()
        self._build_email_tab()

    def _header(self, parent, title, subtitle):
        ctk.CTkLabel(parent, text=title, font=FONT_BOLD,
                     text_color="#e8eaed").pack(pady=(14, 2))
        ctk.CTkLabel(parent, text=subtitle, font=FONT_SMALL,
                     text_color="#9aa0a6").pack(pady=(0, 10))

    def _input_row(self, parent, placeholder, command):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(0, 10))
        entry = ctk.CTkEntry(row, width=260, height=40, font=FONT,
                             corner_radius=12, fg_color="#2b2b2f",
                             border_color="#4a4a52", border_width=1,
                             placeholder_text=placeholder)
        entry.pack(side="left")
        entry.bind("<Return>", lambda e: command())
        btn = ctk.CTkButton(row, text="Проверить", width=120, height=40,
                            font=FONT, corner_radius=12,
                            fg_color="#8ab4f8", hover_color="#6ea0f0",
                            text_color="#101418", command=command)
        btn.pack(side="left", padx=(12, 0))
        return entry, btn

    def _results(self, parent):
        box = ctk.CTkScrollableFrame(parent, fg_color="#2b2b2f",
                                     corner_radius=14)
        box.pack(fill="both", expand=True, padx=20, pady=(4, 8))
        return box

    def _make_rows(self, box, items):
        rows = {}
        for key, label in items:
            line = ctk.CTkFrame(box, fg_color="transparent")
            line.pack(fill="x", padx=8, pady=3)
            ctk.CTkLabel(line, text=label, font=FONT,
                         width=150, anchor="w").pack(side="left")
            val = ctk.CTkLabel(line, text="—", font=FONT, anchor="w")
            val.pack(side="left", padx=(16, 0))
            rows[key] = val
        return rows

    def _build_nick_tab(self):
        tab = self.tabs.tab("Ники")
        self._header(tab, "Проверка никнейма",
                     "Проверим ник на популярных площадках")
        self.nick_entry, self.nick_btn = self._input_row(
            tab, "например, shadowmaster", self.start_nick)
        self.nick_box = self._results(tab)
        self.nick_rows = self._make_rows(self.nick_box,
                                         [(s, s) for s in ALL_NICK_SITES])
        self.nick_status = ctk.CTkLabel(tab, text="Готов к проверке.",
                                        font=FONT_SMALL, text_color="#9aa0a6")
        self.nick_status.pack(pady=(0, 10))
        self.nick_done = 0

    def start_nick(self):
        nick = self.nick_entry.get().strip()
        if not nick:
            self.nick_status.configure(text="Введите ник.",
                                       text_color="#f28b82")
            return
        self.nick_btn.configure(state="disabled")
        self.nick_status.configure(text="Проверяю...", text_color="#9aa0a6")
        for lbl in self.nick_rows.values():
            lbl.configure(text="проверка...", text_color="#9aa0a6")
        self.nick_done = 0
        for site in ALL_NICK_SITES:
            threading.Thread(target=self._nick_worker, args=(site, nick),
                             daemon=True).start()

    def _nick_worker(self, site, nick):
        status, tag = check_nick(site, nick)
        self.after(0, self._nick_update, site, status, tag)

    def _nick_update(self, site, status, tag):
        colors = {"ok": "#81c995", "err": "#f28b82", "warn": "#fdd663"}
        self.nick_rows[site].configure(text=status, text_color=colors[tag])
        self.nick_done += 1
        if self.nick_done >= len(ALL_NICK_SITES):
            self.nick_status.configure(text="Проверка завершена.",
                                       text_color="#81c995")
            self.nick_btn.configure(state="normal")

    def _build_email_tab(self):
        tab = self.tabs.tab("Почта")
        self._header(tab, "Проверка почты",
                     "Формат, домен и занятость ящика")
        self.email_entry, self.email_btn = self._input_row(
            tab, "например, name@gmail.com", self.start_email)
        self.email_box = self._results(tab)
        self.email_rows = self._make_rows(self.email_box, [
            ("fmt",    "Формат адреса"),
            ("dns",    "Домен (DNS)"),
            ("gmail",  "Gmail"),
            ("mailru", "Mail.ru"),
        ])
        self.email_status = ctk.CTkLabel(tab, text="Готов к проверке.",
                                         font=FONT_SMALL,
                                         text_color="#9aa0a6")
        self.email_status.pack(pady=(0, 10))

    def start_email(self):
        email = self.email_entry.get().strip()
        if not email:
            self.email_status.configure(text="Введите адрес.",
                                        text_color="#f28b82")
            return
        self.email_btn.configure(state="disabled")
        self.email_status.configure(text="Проверяю...", text_color="#9aa0a6")
        domain = email.split("@", 1)[-1].lower()
        threading.Thread(target=self._email_chain, args=(email, domain),
                         daemon=True).start()

    def _email_chain(self, email, domain):
        colors = {"ok": "#81c995", "err": "#f28b82", "warn": "#fdd663"}
        fmt = email_format(email)
        self.after(0, self._email_update, "fmt", fmt, colors)
        if fmt[1] == "err":
            self.after(0, self._email_skip, ["dns", "gmail", "mailru"])
            self.after(0, self._email_done)
            return
        self.after(0, self._email_update, "dns", email_domain(domain), colors)
        if domain in ("gmail.com", "googlemail.com"):
            self.after(0, self._email_update, "gmail",
                       email_gmail(email), colors)
            self.after(0, self._email_skip, ["mailru"])
        elif domain.endswith("mail.ru"):
            self.after(0, self._email_update, "mailru",
                       email_mailru(email), colors)
            self.after(0, self._email_skip, ["gmail"])
        else:
            self.after(0, self._email_skip, ["gmail", "mailru"])
        self.after(0, self._email_done)

    def _email_update(self, key, result, colors):
        status, tag = result
        self.email_rows[key].configure(text=status, text_color=colors[tag])

    def _email_skip(self, keys):
        for key in keys:
            self.email_rows[key].configure(text="неприменимо",
                                           text_color="#9aa0a6")

    def _email_done(self):
        self.email_status.configure(text="Проверка завершена.",
                                    text_color="#81c995")
        self.email_btn.configure(state="normal")

if __name__ == "__main__":
    App().mainloop()
