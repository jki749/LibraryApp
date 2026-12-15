import tkinter as tk
from tkinter import ttk, messagebox

USERS = {
    "librarian": {"password": "library2026", "role": "Оператор"},
    "admin":     {"password": "admin2026",   "role": "Администратор"},
}

class AuthService:
    def check_credentials(self, login, password):
        if login in USERS and USERS[login]["password"] == password:
            return USERS[login]["role"]
        raise ValueError("Неверный логин или пароль!")

class LoginForm(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Вход в систему — Учет библиотечного фонда")
        self.geometry("380x240")
        self.resizable(False, False)
        self.auth_service = AuthService()
        self.role = None
        header = tk.Label(self, text="Учет библиотечного фонда\nшкольной библиотеки",
                          font=("Arial", 13, "bold"))
        header.pack(pady=(15, 10))
        form = tk.Frame(self); form.pack(pady=5)
        tk.Label(form, text="Логин:").grid(row=0, column=0, sticky="e", padx=5, pady=5)
        self.login_entry = tk.Entry(form, width=25)
        self.login_entry.grid(row=0, column=1, padx=5, pady=5)
        tk.Label(form, text="Пароль:").grid(row=1, column=0, sticky="e", padx=5, pady=5)
        self.password_entry = tk.Entry(form, width=25, show="*")
        self.password_entry.grid(row=1, column=1, padx=5, pady=5)
        tk.Button(self, text="Войти", command=self.login,
                  bg="#2196F3", fg="white", width=15).pack(pady=12)
        tk.Label(self, text="Роли: Оператор — учет фонда;\nАдминистратор — обслуживание системы",
                 font=("Arial", 8), fg="gray").pack(side=tk.BOTTOM, pady=5)
        self.bind("<Return>", lambda e: self.login())
    def login(self):
        try:
            self.role = self.auth_service.check_credentials(
                self.login_entry.get().strip(), self.password_entry.get())
            self.destroy()
        except ValueError as e:
            messagebox.showerror("Ошибка авторизации", str(e), parent=self)
