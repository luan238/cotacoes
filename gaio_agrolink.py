# =====================================================================
# Carga no Gaio: cotações Agrolink (repositório luan238/cotacoes)
# Lê os CSVs que o robô do GitHub atualiza e grava 2 tabelas:
#   T1_AGROLINK_cotacao_diaria       -> preço por praça/UF, dia a dia
#   T2_AGROLINK_historico_mensal_uf  -> média mensal por produto e UF (desde 2004)
# Rodar no Gaio, onde o objeto `bucket` já existe.
# =====================================================================
from datetime import datetime

import pandas as pd

BASE = "https://raw.githubusercontent.com/luan238/cotacoes/main/dados/"
TABELAS = ["T1_AGROLINK_cotacao_diaria", "T2_AGROLINK_historico_mensal_uf"]
DATA_CARGA = datetime.now().strftime("%Y-%m-%d %H:%M")

for tabela in TABELAS:
    url = f"{BASE}{tabela}.csv?nocache={datetime.now().timestamp():.0f}"
    try:
        df = pd.read_csv(url, dtype=str, keep_default_na=False)
    except Exception as e:
        print(f"ERRO ao baixar {tabela}: {e}. Pulando.")
        continue
    if df.empty:
        print(f"ERRO: {tabela} veio vazia. Mantendo a tabela atual.")
        continue

    df["data_carga"] = DATA_CARGA
    df = df.astype(str)  # o bucket do Gaio só aceita colunas texto
    col_data = "data_preco" if "data_preco" in df else "data"
    print(f"\n{tabela}: {len(df)} linhas | {df[col_data].min()} a {df[col_data].max()}")
    print(df.groupby("cultura").size().to_string())

    tmp = f"{tabela}_tmp"
    bucket.command(f"DROP TABLE IF EXISTS {tmp}")
    bucket.create_df(tmp, df)
    bucket.insert_df(tmp, df)
    bucket.command(f"DROP TABLE IF EXISTS {tabela}")
    bucket.command(f"RENAME TABLE {tmp} TO {tabela}")
    print(f"Sucesso: {tabela} gravada.")

print("\nFim da carga Agrolink.")
