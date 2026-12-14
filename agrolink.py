"""Coleta de cotações da Agrolink.

Uso:
    python agrolink.py diario     -> cotações do dia (milho, soja, sorgo, bovinos, aves, suínos)
    python agrolink.py historico  -> médias mensais por UF (série longa, desde 2004)

Saídas em dados/ (CSV ; separador vírgula, decimal ponto), prontas para o Gaio:
    T1_AGROLINK_cotacao_diaria.csv
    T2_AGROLINK_historico_mensal_uf.csv
"""
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests
from bs4 import BeautifulSoup

BASE = "https://www.agrolink.com.br"
PAGINAS = {
    "milho": "/cotacoes/graos/milho",
    "soja": "/cotacoes/soja-em-grao-sc-60kg",
    "sorgo": "/cotacoes/sorgo-sc-60kg",
    "bovinos": "/cotacoes/carnes/bovinos",
    "frango": "/cotacoes/carnes/aves",
    "suinos": "/cotacoes/carnes/suinos",
}
PRODUTO_PADRAO = {"soja": "Soja em Grão Sc 60Kg", "sorgo": "Sorgo Sc 60Kg"}
DADOS = Path(__file__).parent / "dados"
ARQ_DIARIO = DADOS / "T1_AGROLINK_cotacao_diaria.csv"
ARQ_HIST = DADOS / "T2_AGROLINK_historico_mensal_uf.csv"
MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]

S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131 Safari/537.36"


def baixar(caminho):
    for tentativa in range(3):
        try:
            r = S.get(BASE + caminho if caminho.startswith("/") else caminho, timeout=30)
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            print(f"  erro {caminho} ({e}); tentativa {tentativa + 1}/3")
            time.sleep(5 * (tentativa + 1))
    return None


def num(txt):
    txt = (txt or "").replace("R$", "").replace("\xa0", "").replace("%", "").strip()
    sinal = -1 if "▼" in txt or txt.startswith("-") else 1
    txt = re.sub(r"[^\d,.]", "", txt).replace(".", "").replace(",", ".")
    return sinal * float(txt) if txt else None


def data_br(txt):
    for fmt in ("%d/%m/%y", "%d/%m/%Y"):
        try:
            return datetime.strptime(txt.strip(), fmt).date().isoformat()
        except ValueError:
            pass
    return None


def salvar(df, arq, chaves):
    DADOS.mkdir(exist_ok=True)
    if arq.exists():
        df = pd.concat([pd.read_csv(arq, dtype=str), df.astype(str)], ignore_index=True)
    df = df.drop_duplicates(subset=chaves, keep="last").sort_values(chaves)
    df.to_csv(arq, index=False)
    return len(df)


def coletar_diario():
    hoje = datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat()
    linhas = []
    for cultura, caminho in PAGINAS.items():
        r = baixar(caminho)
        if r is None:
            continue
        tabela = BeautifulSoup(r.text, "lxml").find("table")
        if tabela is None:
            print(f"  AVISO: tabela não encontrada em {cultura} (layout mudou?)")
            continue
        cab = [th.get_text(" ", strip=True).lower() for th in tabela.thead.find_all("th")]
        col = {k: next((i for i, c in enumerate(cab) if c.startswith(k)), None)
               for k in ("produto", "praça", "preço", "variação", "atualização", "freq")}
        n = 0
        for tr in tabela.tbody.find_all("tr"):
            tds = tr.find_all("td")
            if len(tds) < len(cab):
                continue  # linha de agrupamento por data
            txt = lambda k: tds[col[k]].get_text(" ", strip=True) if col[k] is not None else ""
            praca = txt("praça")
            uf = re.search(r"\(([A-Z]{2})\)\s*$", praca)
            link = tr.find("a", href=re.compile(r"historico/ir\?cod="))
            cod = re.search(r"cod=(\d+)", link["href"]).group(1) if link else ""
            uf_hist = re.search(r"uf=([a-z]{2})", link["href"]).group(1) if link else ""
            rotulo = re.match(r"Histórico de preços de (.+) em [A-Z]{2}$", link.get("aria-label", "")) if link else None
            linhas.append({
                "data_preco": data_br(txt("atualização")),
                "cultura": cultura,
                "produto": txt("produto") or (rotulo.group(1) if rotulo else PRODUTO_PADRAO.get(cultura, cultura)),
                "praca": re.sub(r"\s*\([A-Z]{2}\)\s*$", "", praca),
                "uf": uf.group(1) if uf else "",
                "preco_rs": num(txt("preço")),
                "variacao_pct": num(txt("variação")),
                "frequencia": txt("freq"),
                "cod_agrolink": cod,
                "uf_historico": uf_hist,
                "data_coleta": hoje,
            })
            n += 1
        print(f"{cultura}: {n} cotações")
        time.sleep(2)
    if not linhas:
        sys.exit("Nenhuma cotação coletada — verificar o site.")
    total = salvar(pd.DataFrame(linhas), ARQ_DIARIO, ["data_preco", "cultura", "produto", "praca", "uf", "cod_agrolink"])
    print(f"{ARQ_DIARIO.name}: {total} linhas no histórico")


def coletar_historico():
    if not ARQ_DIARIO.exists():
        sys.exit("Rode 'diario' antes: é dele que saem os produtos/UFs do histórico.")
    base = pd.read_csv(ARQ_DIARIO, dtype=str).dropna(subset=["cod_agrolink", "uf_historico"])
    pares = base[["cultura", "cod_agrolink", "uf_historico"]].drop_duplicates()
    linhas = []
    for _, p in pares.iterrows():
        r = baixar(f"/api/cotacoes/historico/ir?cod={p.cod_agrolink}&uf={p.uf_historico}")
        if r is None:
            continue
        s = BeautifulSoup(r.text, "lxml")
        titulo = s.title.get_text() if s.title else ""
        m = re.match(r"Histórico de Preços de (.+?) em .+?\((\w{2})\)", titulo)
        produto, uf = (m.group(1), m.group(2)) if m else ("", p.uf_historico.upper())
        tabela = s.find("table")
        if tabela is None:
            continue
        for tr in tabela.find_all("tr")[1:]:
            cels = [c.get_text(strip=True) for c in tr.find_all(["th", "td"])]
            if not cels or not cels[0].isdigit():
                continue
            for i, v in enumerate(cels[1:13]):
                preco = num(v) if v not in ("·", "-", "") else None
                if preco is not None:
                    linhas.append({"cultura": p.cultura, "produto": produto, "uf": uf,
                                   "data": f"{cels[0]}-{i + 1:02d}-01", "ano": cels[0],
                                   "mes": i + 1, "preco_medio_rs": preco,
                                   "cod_agrolink": p.cod_agrolink})
        print(f"{p.cultura} | {produto} | {uf}: ok")
        time.sleep(2)
    total = salvar(pd.DataFrame(linhas), ARQ_HIST, ["cultura", "produto", "uf", "data"])
    print(f"{ARQ_HIST.name}: {total} linhas")


if __name__ == "__main__":
    modo = sys.argv[1] if len(sys.argv) > 1 else "diario"
    {"diario": coletar_diario, "historico": coletar_historico}[modo]()
