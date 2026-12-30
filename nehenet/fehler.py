"""Ein Fehler, den man dem Benutzer zeigen kann: Kennwort, Satz, naechster Schritt."""


class Fehler(Exception):
    def __init__(self, code, text, schritt=None, **mehr):
        super().__init__(text)
        self.code, self.text, self.schritt, self.mehr = code, text, schritt, mehr

    def als_dict(self):
        return {"ok": False, "code": self.code, "text": self.text, "schritt": self.schritt, **self.mehr}


class Angehalten(Exception):
    """Der Benutzer hat angehalten; kein Fehler."""
