from auth import LoginForm
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from repository import SQLiteBookRepository
from service import CatalogService
import datetime

class AddEditionDialog(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Добавить издание")
        self.geometry("400x680")
        
        tk.Label(self, text="Тип литературы:").grid(row=0, column=0, sticky="w", padx=10, pady=2)
        self.type_combo = ttk.Combobox(self, values=["Учебник", "Художественная"], state="readonly")
        self.type_combo.current(0)
        self.type_combo.grid(row=0, column=1, sticky="ew", padx=10, pady=2)

        fields = [
            ("Сопроводительный документ:", "doc_number"), ("Название:", "title"), 
            ("Предмет (если учебник):", "subject"), ("Класс (если учебник):", "grade"),
            ("Автор(ы):", "authors"), ("Издательство:", "publisher"), 
            ("Год издания:", "year"), ("Цена (руб):", "price"),
            ("Кол-во экземпляров:", "count"), ("Начальный инв. номер:", "inv")
        ]
        self.entries = {}
        
        for i, (label, key) in enumerate(fields, start=1):
            tk.Label(self, text=label).grid(row=i, column=0, sticky="w", padx=10, pady=2)
            entry = tk.Entry(self)
            entry.grid(row=i, column=1, sticky="ew", padx=10, pady=2)
            self.entries[key] = entry
            
        self.entries["count"].insert(0, "1")
        self.entries["inv"].insert(0, "10000")
        self.columnconfigure(1, weight=1)
        
        btn_frame = tk.Frame(self)
        btn_frame.grid(row=len(fields)+1, column=0, columnspan=2, pady=15)
        tk.Button(btn_frame, text="Сохранить", command=self.save, bg="#4CAF50", fg="white").pack(side="left", padx=5)

    def save(self):
        try:
            self.entries['type'] = self.type_combo.get()
            self.master.add_edition_action(self.entries)
            self.destroy()
        except Exception as e:
            messagebox.showerror("Ошибка", str(e), parent=self)


class EditEditionDialog(tk.Toplevel):
    def __init__(self, parent, edition_data):
        super().__init__(parent)
        self.title("Редактировать издание")
        self.geometry("400x350")
        self.ed = edition_data
        
        fields = [("Название:", "title", self.ed.title), ("Предмет:", "subject", self.ed.subject),
                  ("Класс:", "grade", self.ed.grade), ("Автор(ы):", "authors", self.ed.authors),
                  ("Год:", "year", self.ed.year), ("Цена:", "price", self.ed.price)]
        
        self.entries = {}
        for i, (label, key, val) in enumerate(fields):
            tk.Label(self, text=label).grid(row=i, column=0, sticky="w", padx=10, pady=5)
            entry = tk.Entry(self)
            entry.insert(0, str(val) if val else "")
            entry.grid(row=i, column=1, sticky="ew", padx=10, pady=5)
            self.entries[key] = entry
            
        self.columnconfigure(1, weight=1)
        tk.Button(self, text="Сохранить", command=self.save, bg="#4CAF50", fg="white").grid(row=len(fields), column=0, columnspan=2, pady=15)

    def save(self):
        try:
            self.master.save_edition_edit(
                self.ed.id, self.entries["title"].get(), self.entries["authors"].get(),
                self.entries["subject"].get(), self.entries["grade"].get(),
                int(self.entries["year"].get() or 0), float(self.entries["price"].get() or 0)
            )
            self.destroy()
        except Exception as e:
            messagebox.showerror("Ошибка", str(e), parent=self)


class LibraryApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Учет библиотечного фонда")
        self.geometry("1400x750")

        self.repo = SQLiteBookRepository("library.db")
        self.catalog_service = CatalogService(self.repo)

        self._create_menus()

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.tab_catalog = tk.Frame(self.notebook)
        self.notebook.add(self.tab_catalog, text="📚 Каталог изданий")
        self._build_catalog_tab()

        self.tab_inventory = tk.Frame(self.notebook)
        self.notebook.add(self.tab_inventory, text="📋 Инвентарная книга")
        self._build_inventory_tab()

        self.tab_summary = tk.Frame(self.notebook)
        self.notebook.add(self.tab_summary, text="📊 Итоги учета (КСУ)")
        self._build_summary_tab()

        self._load_all_data()

    def _create_menus(self):
        self.menu_catalog = tk.Menu(self, tearoff=0)
        self.menu_catalog.add_command(label="✏️ Редактировать издание", command=self.edit_catalog_item)
        self.menu_catalog.add_command(label="➕ Добавить экземпляры", command=self.add_copies_to_edition)
        self.menu_catalog.add_separator()
        self.menu_catalog.add_command(label="📤 Выдать диапазон", command=self.issue_range_dialog)
        self.menu_catalog.add_command(label="📥 Вернуть диапазон", command=self.return_range_dialog)
        self.menu_catalog.add_command(label="❌ Списать диапазон", command=self.write_off_range_dialog, foreground="red")

        self.menu_inv = tk.Menu(self, tearoff=0)
        self.menu_inv.add_command(label="✏️ Редактировать", command=self.edit_inv_item)
        self.menu_inv.add_command(label="📤 Выдать классу", command=self.issue_to_class)
        self.menu_inv.add_command(label="📥 Вернуть книгу", command=self.return_book)
        self.menu_inv.add_separator()
        self.menu_inv.add_command(label="❌ Списать (ввести акт)", command=self.write_off_item, foreground="red")

    def sort_tree(self, tree, col, reverse):
        data = [(tree.set(child, col), child) for child in tree.get_children('')]
        try:
            data.sort(key=lambda t: float(t[0].replace(',', '.').replace('-', '').replace(' ', '')) if t[0].replace('.', '', 1).replace(',', '').isdigit() else float('inf'), reverse=reverse)
        except ValueError:
            data.sort(reverse=reverse)
        for index, (val, child) in enumerate(data):
            tree.move(child, '', index)
        tree.heading(col, command=lambda: self.sort_tree(tree, col, not reverse))

    def _build_catalog_tab(self):
        toolbar = tk.Frame(self.tab_catalog)
        toolbar.pack(side=tk.TOP, fill=tk.X, pady=5)
        
        tk.Button(toolbar, text="➕ Добавить", command=lambda: AddEditionDialog(self), bg="#2196F3", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(toolbar, text="💾 Экспорт в Excel", command=self.export_to_excel, bg="#607D8B", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(toolbar, text="📥 Импорт из Excel", command=self.import_from_excel, bg="#009688", fg="white").pack(side=tk.LEFT, padx=5)

        tk.Button(toolbar, text="📤 Выдать диапазон", command=self.issue_range_dialog, bg="#FF9800", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(toolbar, text="📥 Вернуть диапазон", command=self.return_range_dialog, bg="#4CAF50", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(toolbar, text="❌ Списать диапазон", command=self.write_off_range_dialog, bg="#F44336", fg="white").pack(side=tk.LEFT, padx=5)
        
        tk.Label(toolbar, text="Поиск:").pack(side=tk.LEFT, padx=(15, 2))
        self.search_cat_var = tk.StringVar()
        self.search_cat_var.trace_add("write", lambda *a: self._load_catalog_data())
        tk.Entry(toolbar, textvariable=self.search_cat_var, width=20).pack(side=tk.LEFT, padx=2)
        
        tk.Label(toolbar, text="Фильтр:").pack(side=tk.LEFT, padx=(15, 2))
        self.filter_combo = ttk.Combobox(toolbar, values=["Все", "Учебник", "Художественная"], state="readonly", width=15)
        self.filter_combo.current(0)
        self.filter_combo.pack(side=tk.LEFT)
        self.filter_combo.bind("<<ComboboxSelected>>", lambda e: self._load_catalog_data())
        
        cols = ("np", "doc", "subject", "author", "title", "year", "qty", "price", "sum", "wo_qty", "wo_act", "left", "ful", "actions")
        heads = ["№ п.п.", "Документ", "Предмет", "Автор", "Название", "Год", "Кол-во", "Цена", "Сумма", "Выбыло", "Акты", "Осталось", "ФУЛ", "..."]
        widths = [50, 100, 90, 120, 200, 60, 60, 70, 80, 70, 90, 70, 110, 40]

        self.tree_catalog = ttk.Treeview(self.tab_catalog, columns=cols, show="headings")
        for col, head, w in zip(cols, heads, widths):
            self.tree_catalog.heading(col, text=head, command=lambda c=col: self.sort_tree(self.tree_catalog, c, False))
            self.tree_catalog.column(col, width=w, anchor="center" if col in ["np", "year", "qty", "price", "sum", "wo_qty", "left", "actions"] else "w")
            
        self.tree_catalog.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.tree_catalog.bind("<Button-3>", self._on_right_click_catalog)
        self.tree_catalog.bind("<Button-1>", self._on_left_click_catalog)

    def _load_catalog_data(self):
        for i in self.tree_catalog.get_children(): self.tree_catalog.delete(i)
        search = self.search_cat_var.get()
        type_f = self.filter_combo.get()
        
        for idx, ed in enumerate(self.catalog_service.get_catalog(type_f, search), start=1):
            self.tree_catalog.insert("", tk.END, values=(
                idx, ed.doc_number, ed.subject, ed.authors, ed.title, ed.year,
                ed.total, f"{ed.price:.2f}", f"{ed.total_sum:.2f}",
                ed.written_off, ed.acts, ed.available, ed.ful_range, "..."
            ))

    def _on_right_click_catalog(self, event):
        item = self.tree_catalog.identify_row(event.y)
        if item:
            self.tree_catalog.selection_set(item)
            self.menu_catalog.post(event.x_root, event.y_root)

    def _on_left_click_catalog(self, event):
        if self.tree_catalog.identify_region(event.x, event.y) == "cell":
            if self.tree_catalog.identify_column(event.x) == "#14":
                item = self.tree_catalog.identify_row(event.y)
                self.tree_catalog.selection_set(item)
                self.menu_catalog.post(event.x_root, event.y_root)

    def get_selected_edition_id(self):
        item = self.tree_catalog.focus()
        if not item:
            messagebox.showwarning("Внимание", "Выберите издание в Каталоге!")
            return None
        title = self.tree_catalog.item(item, "values")[4]
        for ed in self.catalog_service.get_catalog():
            if ed.title == title:
                return ed.id
        return None

    def edit_catalog_item(self):
        ed_id = self.get_selected_edition_id()
        if not ed_id: return
        for ed in self.catalog_service.get_catalog():
            if ed.id == ed_id:
                EditEditionDialog(self, ed)
                break

    def save_edition_edit(self, ed_id, title, authors, subject, grade, year, price):
        self.catalog_service.update_edition(ed_id, title, authors, subject, grade, year, price)
        self._load_all_data()

    def add_copies_to_edition(self):
        ed_id = self.get_selected_edition_id()
        if not ed_id: return
        count_str = simpledialog.askstring("Добавить экземпляры", "Сколько экземпляров добавить?")
        if not count_str: return
        inv_str = simpledialog.askstring("Добавить экземпляры", "Начальный инв. номер:")
        if not inv_str: return
        try:
            self.catalog_service.add_copies_to_edition(ed_id, int(count_str), inv_str)
            self._load_all_data()
            messagebox.showinfo("Успех", "Экземпляры добавлены!")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def issue_range_dialog(self):
        ed_id = self.get_selected_edition_id()
        if not ed_id: return
        start_inv = simpledialog.askstring("Выдача", "Начальный инв. номер диапазона:")
        if not start_inv: return
        end_inv = simpledialog.askstring("Выдача", "Конечный инв. номер диапазона:")
        if not end_inv: return
        class_name = simpledialog.askstring("Выдача", "Введите класс (например, 9-А):")
        if not class_name: return
        try:
            count = self.catalog_service.issue_range(ed_id, start_inv, end_inv, class_name)
            self._load_all_data()
            messagebox.showinfo("Успех", f"Успешно выдано {count} экз. классу {class_name}!" if count else "Свободных книг в диапазоне нет.")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def return_range_dialog(self):
        ed_id = self.get_selected_edition_id()
        if not ed_id: return
        start_inv = simpledialog.askstring("Возврат", "Начальный инв. номер диапазона:")
        if not start_inv: return
        end_inv = simpledialog.askstring("Возврат", "Конечный инв. номер диапазона:")
        if not end_inv: return
        try:
            count = self.catalog_service.return_range(ed_id, start_inv, end_inv)
            self._load_all_data()
            messagebox.showinfo("Успех", f"Успешно возвращено {count} экз.!" if count else "Выданных книг в диапазоне не найдено.")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def write_off_range_dialog(self):
        ed_id = self.get_selected_edition_id()
        if not ed_id: return
        start_inv = simpledialog.askstring("Списание", "Начальный инв. номер диапазона:")
        if not start_inv: return
        end_inv = simpledialog.askstring("Списание", "Конечный инв. номер диапазона:")
        if not end_inv: return
        act_num = simpledialog.askstring("Списание", "Введите номер акта списания:")
        if not act_num: return
        try:
            count = self.catalog_service.write_off_range(ed_id, start_inv, end_inv, act_num)
            self._load_all_data()
            messagebox.showinfo("Успех", f"Успешно списано {count} экз. по акту {act_num}!" if count else "Книг для списания в диапазоне нет.")
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _build_inventory_tab(self):
        toolbar = tk.Frame(self.tab_inventory)
        toolbar.pack(side=tk.TOP, fill=tk.X, pady=5)
        
        tk.Label(toolbar, text="Поиск (назв/автор/инв):").pack(side=tk.LEFT, padx=(5, 2))
        self.search_inv_var = tk.StringVar()
        self.search_inv_var.trace_add("write", lambda *a: self._load_inventory_data())
        tk.Entry(toolbar, textvariable=self.search_inv_var, width=30).pack(side=tk.LEFT, padx=2)

        cols = ("id", "type", "inv", "title", "status", "holder", "act", "actions")
        heads = ["ID", "Тип", "Инв. номер", "Название", "Статус", "Кому выдано", "Акт", "..."]
        widths = [40, 80, 100, 250, 90, 90, 90, 40]

        self.tree_inv = ttk.Treeview(self.tab_inventory, columns=cols, show="headings", selectmode="extended")
        for col, head, w in zip(cols, heads, widths):
            self.tree_inv.heading(col, text=head, command=lambda c=col: self.sort_tree(self.tree_inv, c, False))
            self.tree_inv.column(col, width=w, anchor="center" if col in ["id", "actions"] else "w")
        
        self.tree_inv.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.tree_inv.tag_configure("issued", background="#ffe0b2")
        self.tree_inv.tag_configure("written", background="#ffcdd2", foreground="gray")
        
        self.tree_inv.bind("<Button-3>", self._on_right_click_inv)
        self.tree_inv.bind("<Button-1>", self._on_left_click_inv)

    def _load_inventory_data(self):
        for i in self.tree_inv.get_children(): self.tree_inv.delete(i)
        search = self.search_inv_var.get()
        
        for c in self.catalog_service.get_all_copies(search):
            tag = ""
            if c.status == "Выдан": tag = "issued"
            elif c.status == "Списан": tag = "written"
            
            holder = c.holder if c.holder else "-"
            self.tree_inv.insert("", tk.END, tags=(tag,), values=(
                c.id, c.type, c.inventory_number, c.title, c.status, holder, c.write_off_act, "..."
            ))

    def _on_right_click_inv(self, event):
        item = self.tree_inv.identify_row(event.y)
        if item:
            if item not in self.tree_inv.selection():
                self.tree_inv.selection_set(item)
            self.menu_inv.post(event.x_root, event.y_root)

    def _on_left_click_inv(self, event):
        if self.tree_inv.identify_region(event.x, event.y) == "cell":
            if self.tree_inv.identify_column(event.x) == "#8":
                item = self.tree_inv.identify_row(event.y)
                if item not in self.tree_inv.selection():
                    self.tree_inv.selection_set(item)
                self.menu_inv.post(event.x_root, event.y_root)

    def issue_to_class(self):
        selected = self.tree_inv.selection()
        if not selected: return
        class_name = simpledialog.askstring("Выдача", "Введите класс (например, 9-А):")
        if class_name:
            ids = [self.tree_inv.item(i, "values")[0] for i in selected]
            self.catalog_service.issue_by_class(ids, class_name)
            self._load_all_data()

    def return_book(self):
        selected = self.tree_inv.selection()
        if not selected: return
        for item in selected:
            val = self.tree_inv.item(item, "values")
            if val[4] == "Выдан":
                self.catalog_service.return_copy(val[0])
        self._load_all_data()

    def write_off_item(self):
        selected = self.tree_inv.selection()
        if not selected: return
        act_num = simpledialog.askstring("Списание", "Введите номер акта списания:")
        if act_num:
            try:
                for item in selected:
                    val = self.tree_inv.item(item, "values")
                    self.catalog_service.write_off_copy(val[0], act_num)
                self._load_all_data()
                messagebox.showinfo("Успех", "Экземпляры успешно списаны!")
            except Exception as e:
                messagebox.showerror("Ошибка", str(e))

    def edit_inv_item(self):
        sel = self.tree_inv.focus()
        if not sel: return
        val = self.tree_inv.item(sel, "values")
        new_inv = simpledialog.askstring("Редактирование", "Инвентарный номер:", initialvalue=val[2])
        if new_inv is None: return
        try:
            self.catalog_service.edit_copy(val[0], new_inv, val[4], val[6])
            self._load_all_data()
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))

    def _build_summary_tab(self):
        tk.Label(self.tab_summary, text="Книга суммарного учета библиотечного фонда", font=("Arial", 14, "bold")).pack(pady=10)
        cols = ("row_name", "qty", "sum")
        heads = ["Показатель", "Количество экземпляров", "Сумма в рублях"]
        widths = [300, 200, 200]
        
        self.tree_summary = ttk.Treeview(self.tab_summary, columns=cols, show="headings", height=5)
        for col, head, w in zip(cols, heads, widths):
            self.tree_summary.heading(col, text=head)
            self.tree_summary.column(col, width=w, anchor="center")
            
        self.tree_summary.pack(pady=20)
        
        tk.Button(self.tab_summary, text="🔄 Обновить отчет", command=self._load_summary_data, bg="#2196F3", fg="white").pack(pady=10)

    def _load_summary_data(self):
        for i in self.tree_summary.get_children(): self.tree_summary.delete(i)
        data = self.catalog_service.get_summary()
        today = datetime.date.today().strftime("%d.%m.%Y")

        self.tree_summary.insert("", tk.END, values=(
            f"Состоит на {today}", 
            data['consist_cnt'], 
            f"{data['consist_sum']:.2f}"
        ))
        
        self.tree_summary.insert("", tk.END, values=(
            "Поступило (всего)", 
            data['total_cnt'], 
            f"{data['total_sum']:.2f}"
        ))
        
        self.tree_summary.insert("", tk.END, values=(
            "Выбыло (списано)", 
            data['wo_cnt'], 
            f"{data['wo_sum']:.2f}"
        ))
        
        for child in self.tree_summary.get_children():
            self.tree_summary.item(child, tags=("bold",))
        self.tree_summary.tag_configure("bold", font=("Arial", 10, "bold"))

    def _load_all_data(self):
        self._load_catalog_data()
        self._load_inventory_data()
        self._load_summary_data()

    def add_edition_action(self, entries):
        self.catalog_service.add_new_edition(
            doc_number=entries["doc_number"].get(), type_=entries["type"], 
            title=entries["title"].get(), subject=entries["subject"].get(), 
            grade=entries["grade"].get(), authors=entries["authors"].get(), 
            publisher=entries["publisher"].get(), year=int(entries["year"].get()) if entries["year"].get() else None,
            price=float(entries["price"].get() or 0), count=int(entries["count"].get()), start_inv=entries["inv"].get()
        )
        self._load_all_data()

    def import_from_excel(self):
        filepath = filedialog.askopenfilename(defaultextension=".xlsx",
            filetypes=[("Excel файлы", "*.xlsx")], title="Выберите файл Excel для импорта")
        if not filepath: return
        try:
            imported, skipped = self.catalog_service.import_from_excel(filepath)
            self._load_all_data()
            messagebox.showinfo("Успех", f"Импорт завершен: добавлено {imported} экз., пропущено строк: {skipped}.")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось импортировать файл: {e}")

    def export_to_excel(self):
        filepath = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel файлы", "*.xlsx")],
            title="Сохранить базу данных как...",
            initialfile="Библиотека_выгрузка.xlsx"
        )
        if filepath:
            try:
                self.catalog_service.export_to_excel(filepath)
                messagebox.showinfo("Успех", f"Данные успешно выгружены в файл:\n{filepath}")
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось сохранить файл: {e}")

if __name__ == "__main__":
    login = LoginForm()
    login.mainloop()
    if login.role:
        app = LibraryApp()
        app.title(f"Учет библиотечного фонда — роль: {login.role}")
        app.mainloop()
