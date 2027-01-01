"""Public GET checks for the phase 2 audit. No credentials or cookies."""
import json
import re
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE = "https://merotec.online"
LIB = "romero-softwares/pymtiger"
QUESTIONS = [
    "Como medir uma carga de 500 ms com ScopeTrigger e cursores A e B?",
    "Como exportar dois sinais com uma lacuna para HTML offline?",
    "Quais ferramentas são necessárias para gerar APK e AAB no Android?",
]


def check(url, identify=True):
    req = Request(url)
    if identify:
        req.add_header("User-Agent", "PyMTiger-Portal-Validation/1.0 (+https://github.com/Romero-Softwares/pymtiger)")
    try:
        response = urlopen(req, timeout=20)
    except HTTPError as error:
        response = error
    except OSError as error:
        print(url, type(error).__name__, getattr(error, "reason", ""))
        return
    with response:
        text = response.read().decode("utf8", "replace")
        print(response.status, response.url.split("?")[0], response.headers.get_content_type(), len(text))
        if response.status != 200:
            print("1010" if "1010" in text else "indisponível")
        elif url.startswith(BASE):
            if url.endswith("robots.txt"):
                print(*re.findall(r"(?im)^(?:user-agent|allow|disallow):.*", text))
            else:
                local = Path("server/pymtiger_docs", url.split("/pymtiger/")[1] or "index.html")
                print("local", local.read_text("utf8") == text, text[:95],
                      re.findall(r'<link rel="canonical"[^>]+>', text))
        elif "pypi.org" in url:
            print(json.loads(text)["info"]["version"])
        elif "github.com/repos" in url:
            print(json.loads(text)["sha"])
        elif "/api/v1/" in url:
            print(re.findall(r"(?im)^source:.*", text)[:5])
            print([term for term in ("ScopeTrigger(10", "release = 3", "3.6.1", "scope_html(",
                                     "None", "JDK 21", "Gradle 8.7", "NDK", "build aab") if term in text])
        else:
            visible = re.sub("<script.*?</script>", "", text, flags=re.S)
            print(" ".join(re.sub("<[^>]+>", " ", visible).split())[:550])
            print(re.findall(r"\d{4}-\d\d-\d\dT[\d:.]+Z", text)[:2])


if __name__ == "__main__":
    for path in ("robots.txt", "pymtiger/", "pymtiger/llms.txt", "pymtiger/sitemap.xml",
                 "pymtiger/motor-overload.html", "pymtiger/inspecao-sinais.html", "pymtiger/tasks.html"):
        check(BASE + "/" + path)
    check(BASE + "/pymtiger/llms.txt", False)
    check("https://pypi.org/pypi/pymtiger/json")
    check("https://api.github.com/repos/" + LIB + "/commits/main")
    check("https://context7.com/" + LIB)
    for question in QUESTIONS:
        print(question)
        check("https://context7.com/api/v1/" + LIB + "?tokens=1600&topic=" + quote(question))
