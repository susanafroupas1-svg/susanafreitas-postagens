"""Calcula o preco de cada peca em cada marketplace, para a loja NAO absorver as taxas.

Regra: liquido que sobra = preco atual do site.   preco = (liquido + fixo) / (1 - comissao), arredondado para cima (,90).

Le:     instagram/catalogo_visto.json  (atualizado pelo robo a cada mudanca no site) e marketplaces/taxas.json
Grava:  marketplaces/precos_marketplace.csv e .json   (sem custos nem margens: pode ir ao GitHub)

    python -I -X utf8 ferramentas/precos_marketplace.py

O ciclo.sh roda este script a cada rodada; o arquivo so muda (e so gera commit) quando preco do site ou taxa muda.
"""
import sys, json, csv, math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VISTO = ROOT / "instagram" / "catalogo_visto.json"
TAXAS = ROOT / "marketplaces" / "taxas.json"
SAIDA_CSV = ROOT / "marketplaces" / "precos_marketplace.csv"
SAIDA_JSON = ROOT / "marketplaces" / "precos_marketplace.json"


def r2(x):
    return round(x + 1e-9, 2)


def sobe_para_90(p):
    """Menor valor terminado em ,90 que seja >= p."""
    return r2(math.ceil(p - 0.90 - 1e-9) + 0.90)


def taxa_em(preco, faixas):
    lo = 0.0
    for f in faixas:
        hi = f["ate"] if f["ate"] is not None else float("inf")
        if lo <= preco < hi:
            return f
        lo = hi
    return faixas[-1]


def preco_para_liquido(liquido, faixas):
    """Menor preco (terminado em ,90) cujo liquido apos a taxa da sua faixa e >= liquido desejado."""
    melhor, lo = None, 0.0
    for f in faixas:
        hi = f["ate"] if f["ate"] is not None else float("inf")
        p = sobe_para_90(max((liquido + f["fixo"]) / (1 - f["pct"]), lo))
        if p < hi and (melhor is None or p < melhor):
            melhor = p
        lo = hi
    return melhor


def main():
    visto = json.loads(VISTO.read_text(encoding="utf-8"))
    cfg = json.loads(TAXAS.read_text(encoding="utf-8"))
    mkts = cfg["marketplaces"]
    pecas = sorted((v for v in visto["pecas"].values()
                    if v.get("situacao") == "ativa" and v.get("preco_por") and not v.get("pendente")), key=lambda v: v["sku"])
    linhas = []
    for v in pecas:
        liq = float(v["preco_por"])
        linha = dict(sku=v["sku"], nome=v["nome"], categoria=v["categoria"], preco_site=r2(liq))
        for chave, m in mkts.items():
            p = preco_para_liquido(liq, m["faixas"])
            f = taxa_em(p, m["faixas"])
            taxa = r2(p * f["pct"] + f["fixo"])
            linha[chave] = dict(preco=p, taxa_rs=taxa, liquido=r2(p - taxa), acrescimo_pct=round((p / liq - 1) * 100, 1))
        linhas.append(linha)

    cols = ["sku", "nome", "categoria", "preco_site"]
    for chave, m in mkts.items():
        cols += [f"{chave}_preco", f"{chave}_taxa_rs", f"{chave}_liquido", f"{chave}_acresc_pct"]
    cols += ["taxas_confirmadas"]
    conf = "sim" if all(m.get("confirmado") for m in mkts.values()) else "NAO (estimativa)"
    with open(SAIDA_CSV, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(cols)
        for l in linhas:
            row = [l["sku"], l["nome"], l["categoria"], f"{l['preco_site']:.2f}".replace(".", ",")]
            for chave in mkts:
                d = l[chave]
                row += [f"{d['preco']:.2f}".replace(".", ","), f"{d['taxa_rs']:.2f}".replace(".", ","),
                        f"{d['liquido']:.2f}".replace(".", ","), str(d["acrescimo_pct"]).replace(".", ",")]
            row.append(conf)
            w.writerow(row)
    SAIDA_JSON.write_text(json.dumps(dict(taxas_confirmadas=conf, pecas=linhas), ensure_ascii=False, indent=1), encoding="utf-8")

    # confere a regra de ouro: nunca sobra menos que o preco do site
    ruins = [(l["sku"], c) for l in linhas for c in mkts if l[c]["liquido"] + 0.005 < l["preco_site"]]
    print(f"{len(linhas)} pecas x {len(mkts)} marketplaces -> {SAIDA_CSV.relative_to(ROOT)}  (taxas confirmadas: {conf})")
    if ruins:
        print("ERRO: liquido abaixo do preco do site em:", ruins[:5])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
