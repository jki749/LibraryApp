class Edition:
    def __init__(self, id=None, doc_number="", status="Действующие", type_="Учебник", title="", subject="", grade="", authors="", publisher="", year=None, price=0.0, total=0, available=0, written_off=0, ful_range="", acts=""):
        self.id = id
        self.doc_number = doc_number
        self.status = status
        self.type = type_
        self.title = title
        self.subject = subject
        self.grade = grade
        self.authors = authors
        self.publisher = publisher
        self.year = year
        self.price = price
        self.total = total
        self.available = available
        self.written_off = written_off
        self.ful_range = ful_range
        self.acts = acts
        
    @property
    def total_sum(self):
        return self.price * self.total

class BookCopy:
    def __init__(self, id=None, edition_id=None, inventory_number="", status="В наличии", write_off_act="", holder=""):
        self.id = id
        self.edition_id = edition_id
        self.inventory_number = inventory_number
        self.status = status
        self.write_off_act = write_off_act
        self.holder = holder

class CopyDetails:
    def __init__(self, id, inventory_number, status, title, authors, subject, grade, type_, write_off_act="", holder=""):
        self.id = id
        self.inventory_number = inventory_number
        self.status = status
        self.title = title
        self.authors = authors
        self.subject = subject
        self.grade = grade
        self.type = type_
        self.write_off_act = write_off_act
        self.holder = holder