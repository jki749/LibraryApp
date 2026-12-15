from models import Edition
import openpyxl
from openpyxl.styles import Font

class CatalogService:
    def __init__(self, repository):
        self.repo = repository
    def import_from_excel(self, filepath):
        wb = openpyxl.load_workbook(filepath)
        ws_cat = wb["Каталог изданий"]
        ws_inv = wb["Инвентарная книга"]
        headers_cat = [c.value for c in ws_cat[1]]
        ic = {h: i for i, h in enumerate(headers_cat)}
        editions_by_title = {}
        for row in ws_cat.iter_rows(min_row=2, values_only=True):
            title = row[ic["Название"]]
            if not title or title in editions_by_title:
                continue
            year = row[ic["Год"]]
            edition = Edition(
                doc_number=str(row[ic["Документ"]] or ""),
                type_=str(row[ic["Тип"]] or "Учебник"),
                title=str(title),
                subject=str(row[ic["Предмет"]] or ""),
                authors=str(row[ic["Автор"]] or ""),
                year=int(year) if isinstance(year, (int, float)) else None,
                price=float(row[ic["Цена"]] or 0))
            edition.id = self.repo.add_edition_raw(edition)
            editions_by_title[edition.title] = edition
        headers_inv = [c.value for c in ws_inv[1]]
        ii = {h: i for i, h in enumerate(headers_inv)}
        imported_copies, skipped = 0, 0
        for row in ws_inv.iter_rows(min_row=2, values_only=True):
            title = row[ii["Название"]]
            inv = row[ii["Инв. номер"]]
            if not title or not inv or title not in editions_by_title:
                skipped += 1
                continue
            edition = editions_by_title[title]
            try:
                self.repo.add_copy_raw(edition.id, str(inv),
                                       str(row[ii["Статус"]] or "В наличии"),
                                       str(row[ii["Акт списания"]] or ""))
                imported_copies += 1
            except Exception:
                skipped += 1
        return imported_copies, skipped

    def get_catalog(self, type_filter="", search_query=""):
        return self.repo.get_all_editions(type_filter, search_query)

    def get_all_copies(self, search_query=""):
        return self.repo.get_all_copies(search_query)

    def get_copies(self, edition_id):
        return self.repo.get_copies_by_edition(edition_id)

    def add_new_edition(self, doc_number, type_, title, subject, grade, authors, publisher, year, price, count, start_inv):
        if not title.strip(): raise ValueError("Название не может быть пустым!")
        new_edition = Edition(doc_number=doc_number, type_=type_, title=title, subject=subject, grade=grade, authors=authors, publisher=publisher, year=year, price=price)
        self.repo.add_edition_with_copies(new_edition, count, start_inv)

    def add_copies_to_edition(self, edition_id, count, start_inv):
        if count < 1: raise ValueError("Количество экземпляров должно быть больше 0!")
        self.repo.add_copies_to_edition(edition_id, count, start_inv)

    def update_edition(self, edition_id, title, authors, subject, grade, year, price):
        if not title.strip(): raise ValueError("Название не может быть пустым!")
        self.repo.update_edition(edition_id, title, authors, subject, grade, year, price)

    def issue_by_class(self, copy_ids, class_name):
        if not class_name.strip(): raise ValueError("Укажите класс!")
        self.repo.issue_by_class(copy_ids, class_name)
        
    def return_copy(self, copy_id):
        self.repo.return_copy(copy_id)

    def write_off_copy(self, copy_id, act_number):
        if not act_number.strip(): raise ValueError("Необходимо указать номер акта списания!")
        self.repo.write_off_copy(copy_id, act_number)

    def edit_copy(self, copy_id, inv_number, status, write_off_act):
        if not inv_number.strip(): raise ValueError("Инв. номер не может быть пустым!")
        self.repo.update_copy(copy_id, inv_number, status, write_off_act)

    def issue_range(self, edition_id, start_inv, end_inv, class_name):
        if not class_name.strip(): raise ValueError("Укажите класс!")
        if not start_inv.isdigit() or not end_inv.isdigit(): raise ValueError("Номера должны быть числами!")
        if int(start_inv) > int(end_inv): raise ValueError("Начальный номер должен быть меньше конечного!")
        return self.repo.issue_range(edition_id, start_inv, end_inv, class_name)

    def return_range(self, edition_id, start_inv, end_inv):
        if not start_inv.isdigit() or not end_inv.isdigit(): raise ValueError("Номера должны быть числами!")
        if int(start_inv) > int(end_inv): raise ValueError("Начальный номер должен быть меньше конечного!")
        return self.repo.return_range(edition_id, start_inv, end_inv)

    def write_off_range(self, edition_id, start_inv, end_inv, act_number):
        if not act_number.strip(): raise ValueError("Укажите номер акта!")
        if not start_inv.isdigit() or not end_inv.isdigit(): raise ValueError("Номера должны быть числами!")
        if int(start_inv) > int(end_inv): raise ValueError("Начальный номер должен быть меньше конечного!")
        return self.repo.write_off_range(edition_id, start_inv, end_inv, act_number)

    def get_summary(self):
        return self.repo.get_summary()

    def export_to_excel(self, filepath):
        wb = openpyxl.Workbook()
        ws_catalog = wb.active
        ws_catalog.title = "Каталог изданий"
        headers_cat = ["Тип", "Документ", "Предмет", "Автор", "Название", "Год", "Кол-во", "Цена", "Сумма", "Выбыло(шт)", "Акты", "Осталось", "ФУЛ"]
        ws_catalog.append(headers_cat)
        for cell in ws_catalog[1]: cell.font = Font(bold=True)
        for ed in self.get_catalog():
            ws_catalog.append([ed.type, ed.doc_number, ed.subject, ed.authors, ed.title, ed.year, ed.total, ed.price, ed.total_sum, ed.written_off, ed.acts, ed.available, ed.ful_range])

        ws_inv = wb.create_sheet("Инвентарная книга")
        headers_inv = ["ID", "Тип", "Инв. номер", "Название", "Статус", "Кому выдано", "Акт списания"]
        ws_inv.append(headers_inv)
        for cell in ws_inv[1]: cell.font = Font(bold=True)
        for c in self.get_all_copies():
            ws_inv.append([c.id, c.type, c.inventory_number, c.title, c.status, c.holder if c.holder else "-", c.write_off_act])

        wb.save(filepath)