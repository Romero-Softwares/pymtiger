"""Summarize observed answers only, separating rounds and search settings."""
import csv
from collections import defaultdict
from pathlib import Path


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        if row["integracao"] != "nenhuma":
            continue
        key = tuple(row[k] for k in ("rodada", "canal", "modelo_ou_buscador", "busca_ativa"))
        groups[key].append(row)
    for key, items in groups.items():
        print(*key)
        if key[1] == "web":
            values = [bool(r["posicao"]) for r in items if len(r["top5_urls"].split("|")) == 5
                      and all(r["top5_urls"].split("|")) and r["posicao"] in ("", "1", "2", "3", "4", "5")]
            print("top5", f"{sum(values)}/{len(values)}" if values else "pendente")
        else:
            for field in ("mencionou", "recomendou_com_justificativa"):
                values = [int(r[field]) for r in items if r[field] in ("0", "1")]
                print(field, f"{sum(values)}/{len(values)}" if values else "pendente")


if __name__ == "__main__":
    with Path(__file__).with_name("avaliacao-descoberta.csv").open(encoding="utf-8-sig", newline="") as file:
        summarize(csv.DictReader(file))
