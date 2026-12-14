# cotacoes

Robô que coleta cotações da [Agrolink](https://www.agrolink.com.br/cotacoes) e monta histórico para o Gaio.

**Culturas:** milho, soja, sorgo, bovinos, frango e suínos.

| Tabela (Gaio) | Conteúdo | Atualização |
|---|---|---|
| `dados/T1_AGROLINK_cotacao_diaria.csv` | Preço por praça/UF, variação e data do preço | 12h e 18h, seg–sáb |
| `dados/T2_AGROLINK_historico_mensal_uf.csv` | Média mensal por produto e UF (desde 2004) | Domingo |

Link para o Gaio (CSV bruto):
`https://raw.githubusercontent.com/luan238/cotacoes/main/dados/T1_AGROLINK_cotacao_diaria.csv`

Rodar à mão: aba **Actions → Cotações Agrolink → Run workflow** (`diario` ou `historico`), ou `python agrolink.py diario`.

Obs.: a Agrolink mostra só as 30 atualizações mais recentes de cada página; por isso o robô roda 2x/dia e o histórico diário cresce a partir do início da coleta. A série mensal por UF cobre o passado.
