"""Sessão local do hospedeiro WKWebView, sem servidor HTTP."""
from secrets import token_urlsafe
from urllib.parse import parse_qs

from ..web import render
from .android_ui import start


class IOSSession:
    def __init__(self, module, files_dir):
        self.session = start(module, files_dir)
        self.token = token_urlsafe()

    def page(self, form=None):
        if form is not None:
            try:
                data = parse_qs(form, keep_blank_values=True, max_num_fields=1024)
            except ValueError:
                return render(self.session, self.token)
            if data.get("_token") != [self.token]:
                return render(self.session, self.token)
            values = {field.key: (field.key in data if field.checkbox
                                  else data.get(field.key, [""])[0])
                      for field in self.session.page.fields}
            self.session.submit(data.get("_cmd", [""])[0], values)
            self.token = token_urlsafe()
        return render(self.session, self.token)
