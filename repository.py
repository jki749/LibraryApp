import sqlite3
from models import Edition, BookCopy, CopyDetails

class IBookRepository:
    def get_all_editions(self, type_filter="", search_query=""): pass
    def get_copies_by_edition(self, edition_id): pass
    def get_all_copies(self, search_query=""): pass
    def add_edition_with_copies(self, edition, copies_count, start_inv): pass
    def add_copies_to_edition(self, edition_id, copies_count, start_inv): pass
    def update_edition(self, edition_id, title, authors, subject, grade, year, price): pass
    def update_copy(self, copy_id, inv_number, status, write_off_act): pass
    def issue_by_class(self, copy_ids, class_name): pass
    def return_copy(self, copy_id): pass
    def write_off_copy(self, copy_id, act_number): pass
    def issue_range(self, edition_id, start_inv, end_inv, class_name): pass
    def return_range(self, edition_id, start_inv, end_inv): pass
    def write_off_range(self, edition_id, start_inv, end_inv, act_number): pass
    def get_summary(self): pass

class SQLiteBookRepository(IBookRepository):
    def __init__(self, db_path):
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self):
        cursor = self.conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS Editions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_number TEXT, status TEXT, type TEXT, title TEXT, subject TEXT, 
                grade TEXT, authors TEXT, publisher TEXT, year INTEGER, price REAL
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS Copies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                edition_id INTEGER, inventory_number TEXT UNIQUE, status TEXT, write_off_act TEXT,
                FOREIGN KEY(edition_id) REFERENCES Editions(id)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS Loans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                copy_id INTEGER, class_name TEXT, issue_date TEXT, return_date TEXT,
                FOREIGN KEY(copy_id) REFERENCES Copies(id)
            )
        """)
        self.conn.commit()
    def add_edition_raw(self, edition):
        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT INTO Editions (doc_number, status, type, title, subject, grade, "
            "authors, publisher, year, price) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (edition.doc_number, edition.status, edition.type, edition.title,
             edition.subject, edition.grade, edition.authors, edition.publisher,
             edition.year, edition.price))
        self.conn.commit()
        return cursor.lastrowid

    def add_copy_raw(self, edition_id, inv_number, status, write_off_act):
        cursor = self.conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO Copies (edition_id, inventory_number, status, write_off_act) "
                "VALUES (?, ?, ?, ?)",
                (edition_id, inv_number, status, write_off_act))
            self.conn.commit()
        except sqlite3.IntegrityError:
            self.conn.rollback()
            raise ValueError("Экземпляр с таким инвентарным номером уже существует!")

    def get_all_editions(self, type_filter="", search_query=""):
        cursor = self.conn.cursor()
        query = """
            SELECT e.*, 
                   COUNT(c.id) as total,
                   SUM(CASE WHEN c.status = 'В наличии' THEN 1 ELSE 0 END) as available,
                   SUM(CASE WHEN c.status = 'Списан' THEN 1 ELSE 0 END) as written_off,
                   MIN(CAST(c.inventory_number AS INTEGER)) as min_inv,
                   MAX(CAST(c.inventory_number AS INTEGER)) as max_inv,
                   GROUP_CONCAT(DISTINCT CASE WHEN c.write_off_act != '' THEN c.write_off_act END) as acts
            FROM Editions e
            LEFT JOIN Copies c ON e.id = c.edition_id
            WHERE 1=1
        """
        params = []
        if type_filter and type_filter != "Все":
            query += " AND e.type = ? "
            params.append(type_filter)
        if search_query:
            query += " AND (e.title LIKE ? OR e.authors LIKE ? OR c.inventory_number LIKE ?)"
            like_q = f"%{search_query}%"
            params.extend([like_q, like_q, like_q])
        query += " GROUP BY e.id ORDER BY e.subject, e.grade, e.title"
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        result = []
        for r in rows:
            ful = f"{r['min_inv']} - {r['max_inv']}" if r['min_inv'] else "Нет"
            result.append(Edition(
                id=r['id'], doc_number=r['doc_number'], status=r['status'], type_=r['type'], 
                title=r['title'], subject=r['subject'], grade=r['grade'], authors=r['authors'],
                publisher=r['publisher'], year=r['year'], price=r['price'],
                total=r['total'], available=r['available'] or 0, 
                written_off=r['written_off'] or 0, ful_range=ful, acts=r['acts'] or "-"
            ))
        return result

    def get_copies_by_edition(self, edition_id):
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT c.*, l.class_name as holder
            FROM Copies c
            LEFT JOIN Loans l ON c.id = l.copy_id AND l.return_date IS NULL
            WHERE c.edition_id = ? 
            ORDER BY CAST(c.inventory_number AS INTEGER)
        """, (edition_id,))
        rows = cursor.fetchall()
        return [BookCopy(id=r['id'], edition_id=r['edition_id'], inventory_number=r['inventory_number'], 
                         status=r['status'], write_off_act=r['write_off_act'], holder=r['holder']) for r in rows]

    def get_all_copies(self, search_query=""):
        cursor = self.conn.cursor()
        query = """
            SELECT c.*, e.title, e.authors, e.subject, e.grade, e.type, l.class_name as holder
            FROM Copies c 
            JOIN Editions e ON c.edition_id = e.id
            LEFT JOIN Loans l ON c.id = l.copy_id AND l.return_date IS NULL
            WHERE 1=1
        """
        params = []
        if search_query:
            query += " AND (e.title LIKE ? OR e.authors LIKE ? OR c.inventory_number LIKE ?)"
            like_q = f"%{search_query}%"
            params.extend([like_q, like_q, like_q])
        query += " ORDER BY e.type, e.title, CAST(c.inventory_number AS INTEGER)"
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [CopyDetails(
            id=r['id'], inventory_number=r['inventory_number'], status=r['status'],
            title=r['title'], authors=r['authors'], subject=r['subject'], grade=r['grade'], type_=r['type'],
            write_off_act=r['write_off_act'], holder=r['holder']
        ) for r in rows]

    def add_edition_with_copies(self, edition, copies_count, start_inv):
        cursor = self.conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO Editions (doc_number, status, type, title, subject, grade, authors, publisher, year, price)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (edition.doc_number, edition.status, edition.type, edition.title, edition.subject, 
                  edition.grade, edition.authors, edition.publisher, edition.year, edition.price))
            edition_id = cursor.lastrowid
            for i in range(copies_count):
                inv_num = str(int(start_inv) + i)
                cursor.execute("INSERT INTO Copies (edition_id, inventory_number, status, write_off_act) VALUES (?, ?, 'В наличии', '')", (edition_id, inv_num))
            self.conn.commit()
        except Exception as e:
            self.conn.rollback()
            raise e

    def add_copies_to_edition(self, edition_id, copies_count, start_inv):
        cursor = self.conn.cursor()
        try:
            for i in range(copies_count):
                inv_num = str(int(start_inv) + i)
                cursor.execute("INSERT INTO Copies (edition_id, inventory_number, status, write_off_act) VALUES (?, ?, 'В наличии', '')", (edition_id, inv_num))
            self.conn.commit()
        except Exception as e:
            self.conn.rollback()
            raise e

    def update_edition(self, edition_id, title, authors, subject, grade, year, price):
        cursor = self.conn.cursor()
        cursor.execute("UPDATE Editions SET title = ?, authors = ?, subject = ?, grade = ?, year = ?, price = ? WHERE id = ?", (title, authors, subject, grade, year, price, edition_id))
        self.conn.commit()

    def update_copy(self, copy_id, inv_number, status, write_off_act):
        cursor = self.conn.cursor()
        try:
            cursor.execute("UPDATE Copies SET inventory_number = ?, status = ?, write_off_act = ? WHERE id = ?", (inv_number, status, write_off_act, copy_id))
            self.conn.commit()
        except sqlite3.IntegrityError:
            raise ValueError("Экземпляр с таким инвентарным номером уже существует!")

    def issue_by_class(self, copy_ids, class_name):
        cursor = self.conn.cursor()
        for cid in copy_ids:
            cursor.execute("UPDATE Copies SET status = 'Выдан' WHERE id = ?", (cid,))
            cursor.execute("INSERT INTO Loans (copy_id, class_name, issue_date) VALUES (?, ?, date('now'))", (cid, class_name))
        self.conn.commit()

    def return_copy(self, copy_id):
        cursor = self.conn.cursor()
        cursor.execute("UPDATE Loans SET return_date = date('now') WHERE copy_id = ? AND return_date IS NULL", (copy_id,))
        cursor.execute("UPDATE Copies SET status = 'В наличии' WHERE id = ?", (copy_id,))
        self.conn.commit()

    def write_off_copy(self, copy_id, act_number):
        cursor = self.conn.cursor()
        cursor.execute("UPDATE Copies SET status = 'Списан', write_off_act = ? WHERE id = ?", (act_number, copy_id))
        self.conn.commit()

    def issue_range(self, edition_id, start_inv, end_inv, class_name):
        cursor = self.conn.cursor()
        cursor.execute("SELECT id FROM Copies WHERE edition_id = ? AND CAST(inventory_number AS INTEGER) BETWEEN ? AND ? AND status = 'В наличии'", (edition_id, int(start_inv), int(end_inv)))
        copies = cursor.fetchall()
        for c in copies:
            cursor.execute("UPDATE Copies SET status = 'Выдан' WHERE id = ?", (c['id'],))
            cursor.execute("INSERT INTO Loans (copy_id, class_name, issue_date) VALUES (?, ?, date('now'))", (c['id'], class_name))
        self.conn.commit()
        return len(copies)

    def return_range(self, edition_id, start_inv, end_inv):
        cursor = self.conn.cursor()
        cursor.execute("SELECT id FROM Copies WHERE edition_id = ? AND CAST(inventory_number AS INTEGER) BETWEEN ? AND ? AND status = 'Выдан'", (edition_id, int(start_inv), int(end_inv)))
        copies = cursor.fetchall()
        for c in copies:
            cursor.execute("UPDATE Copies SET status = 'В наличии' WHERE id = ?", (c['id'],))
            cursor.execute("UPDATE Loans SET return_date = date('now') WHERE copy_id = ? AND return_date IS NULL", (c['id'],))
        self.conn.commit()
        return len(copies)

    def write_off_range(self, edition_id, start_inv, end_inv, act_number):
        cursor = self.conn.cursor()
        cursor.execute("SELECT id FROM Copies WHERE edition_id = ? AND CAST(inventory_number AS INTEGER) BETWEEN ? AND ? AND status != 'Списан'", (edition_id, int(start_inv), int(end_inv)))
        copies = cursor.fetchall()
        for c in copies:
            cursor.execute("UPDATE Copies SET status = 'Списан', write_off_act = ? WHERE id = ?", (act_number, c['id']))
        self.conn.commit()
        return len(copies)

    def get_summary(self):
        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(id) as cnt, SUM(price) as total_sum FROM (SELECT c.id, e.price FROM Copies c JOIN Editions e ON c.edition_id = e.id)")
        total_data = cursor.fetchone()
        cursor.execute("SELECT COUNT(c.id) as cnt, SUM(e.price) as total_sum FROM Copies c JOIN Editions e ON c.edition_id = e.id WHERE c.status = 'Списан'")
        wo_data = cursor.fetchone()
        consist_cnt = (total_data['cnt'] or 0) - (wo_data['cnt'] or 0)
        consist_sum = (total_data['total_sum'] or 0) - (wo_data['total_sum'] or 0)
        
        return {
            "total_cnt": total_data['cnt'] or 0, "total_sum": total_data['total_sum'] or 0,
            "wo_cnt": wo_data['cnt'] or 0, "wo_sum": wo_data['total_sum'] or 0,
            "consist_cnt": consist_cnt, "consist_sum": consist_sum
        }