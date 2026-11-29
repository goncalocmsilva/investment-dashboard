"""Diagnostico: mostra o que o yfinance devolve para cada ticker da carteira.
Correr:  .\.venv\Scripts\python test_prices.py
"""
import json
import prices

with open("portfolio.json", "r", encoding="utf-8") as f:
    p = json.load(f)

print("yfinance versao:", end=" ")
try:
    import yfinance as yf
    print(yf.__version__)
except Exception as e:
    print("ERRO a importar yfinance:", e)

fx = prices._eur_usd_rate()
print(f"\nTaxa USD->EUR usada: {fx:.4f}  (fallback e 0.873)\n")

for h in p["holdings"]:
    t = h["ticker"]
    raw = prices.get_stock_price(t)
    if raw is None:
        print(f"  {t:8} -> FALHOU (yfinance nao devolveu preco)")
    else:
        eur = raw if t in prices.EUR_TICKERS else raw * fx
        moeda = "EUR" if t in prices.EUR_TICKERS else "USD"
        print(f"  {t:8} -> {raw:.2f} {moeda}  =  {eur:.2f} EUR")

print("\nSe TODOS falharem: e problema de rede/yfinance no teu PC (nao do dashboard).")
print("Se alguns funcionarem: o dashboard vai usar esses ao vivo e o resto fica estatico.")
