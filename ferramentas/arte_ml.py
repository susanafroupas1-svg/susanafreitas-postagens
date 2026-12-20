"""Gera as imagens de anuncio para o Mercado Livre (1200x1540, vertical 4:5 de moda).

Por peca (SKUs em marketplaces/artes_ml/config.json), grava em marketplaces/artes_ml/<SKU>/:
    01_capa.jpg         foto da peca, fundo liso, SEM texto/logo (exigencia do ML para a capa)
    02_detalhe.jpg      aproximacao do corpo da peca (zoom), sem texto
    03_medidas.jpg      tabela de medidas — so e gerada quando marketplaces/medidas/<SKU>.json estiver preenchido

Gatilho das medidas: copie/edite marketplaces/medidas/<SKU>.json (modelo criado automaticamente) e rode de novo:
    python -I -X utf8 ferramentas/arte_ml.py

Regras do ML consideradas (fontes de terceiros; confirme na Central de Ajuda): capa sem texto, logo ou marca d'agua; fundo liso
(branco, cinza ou creme em moda); sem contato externo (WhatsApp/site) em nenhuma imagem.
"""
import sys, json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from PIL import Image, ImageDraw, ImageFilter
import base, midia

ROOT = base.ROOT
PASTA = ROOT / "marketplaces"
SAIDA = PASTA / "artes_ml"
MEDIDAS = PASTA / "medidas"
W, H = 1200, 1540


def abrir(row):
    return Image.open(base.CAT / row["imagem_arquivo"]).convert("RGB")


def capa(im):
    """Escala pela altura (sem cortar a peca nem os pes) e completa as laterais estendendo o fundo liso."""
    h = H
    w = round(im.width * h / im.height)
    fg = im.resize((w, h), Image.LANCZOS)
    if w >= W:
        x = (w - W) // 2
        return fg.crop((x, 0, x + W, H))
    tela = Image.new("RGB", (W, H))
    x0 = (W - w) // 2
    esq = fg.crop((0, 0, 1, h)).resize((x0, h))
    dir_ = fg.crop((w - 1, 0, w, h)).resize((W - x0 - w, h))
    tela.paste(esq, (0, 0)); tela.paste(fg, (x0, 0)); tela.paste(dir_, (x0 + w, 0))
    return tela.filter(ImageFilter.GaussianBlur(0.0))


def detalhe(im):
    """Aproximacao do corpo da peca (do rosto ate a barra da saia, sem os pes)."""
    cw = round(im.width * 0.80)
    ch = round(cw * H / W)
    x = (im.width - cw) // 2
    y = round(im.height * 0.10)
    y = min(y, im.height - ch)
    rec = im.crop((x, y, x + cw, y + ch)).resize((W, H), Image.LANCZOS)
    return rec.filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))


def modelo_medidas(sku, nome):
    return {"sku": sku, "peca": nome, "unidade": "cm",
            "colunas": ["Busto", "Cintura", "Quadril", "Comprimento"],
            "tamanhos": {"P": {"Busto": None, "Cintura": None, "Quadril": None, "Comprimento": None},
                         "M": {"Busto": None, "Cintura": None, "Quadril": None, "Comprimento": None},
                         "G": {"Busto": None, "Cintura": None, "Quadril": None, "Comprimento": None}},
            "_leia": "Troque os null pelos numeros em cm (use ponto decimal). Apague as linhas de tamanhos que a peca nao tem."}


def tabela_medidas(dados):
    cols = dados["colunas"]
    tam = dados["tamanhos"]
    img = Image.new("RGB", (W, H), midia.PEARL)
    d = ImageDraw.Draw(img)
    midia.centralizado(d, 150, "TABELA DE MEDIDAS", midia.fonte(midia.SERIF_B, 64), midia.ESPRESSO, W)
    midia.centralizado(d, 245, dados["peca"], midia.fonte(midia.SERIF_I, 44), midia.MOCHA, W)
    d.line((300, 320, W - 300, 320), fill=midia.FENDI, width=3)
    n = len(cols) + 1
    x0, x1 = 90, W - 90
    cw = (x1 - x0) / n
    y = 380
    fcab, fcel = midia.fonte(midia.SANS_B, 40), midia.fonte(midia.SANS, 46)
    for i, t in enumerate(["Tamanho"] + cols):
        cx = x0 + cw * i + cw / 2
        d.text((cx, y), t, font=fcab, fill=midia.MOCHA, anchor="mm")
    y += 55
    d.line((x0, y, x1, y), fill=midia.FENDI, width=3)
    y += 75
    for k, linha in tam.items():
        d.rounded_rectangle((x0, y - 48, x1, y + 48), radius=14, fill=(243, 236, 228))
        d.text((x0 + cw / 2, y), k, font=midia.fonte(midia.SANS_B, 52), fill=midia.ESPRESSO, anchor="mm")
        for i, c in enumerate(cols, start=1):
            v = linha[c]
            txt = v if isinstance(v, str) and v else ((f"{v:g}".replace(".", ",")) if isinstance(v, (int, float)) else "-")
            d.text((x0 + cw * i + cw / 2, y), txt, font=fcel, fill=midia.ESPRESSO, anchor="mm")
        y += 112
    d.text((W / 2, y + 60), dados.get("rodape") or f"Medidas da peça, em {dados.get('unidade', 'cm')}.", font=midia.fonte(midia.SANS, 34),
           fill=midia.MOCHA, anchor="mm")
    return img


def completo(dados):
    return all(isinstance(v, (int, float, str)) and v != "" for linha in dados["tamanhos"].values() for v in linha.values()) and bool(dados["tamanhos"])


def main():
    cfg = json.loads((SAIDA / "config.json").read_text(encoding="utf-8"))
    rows = {r["sku"]: r for r in base.carregar()}
    MEDIDAS.mkdir(parents=True, exist_ok=True)
    for sku in cfg["skus"]:
        r = rows[sku]
        pasta = SAIDA / sku
        pasta.mkdir(parents=True, exist_ok=True)
        im = abrir(r)
        capa(im).save(pasta / "01_capa.jpg", quality=95, subsampling=0)
        detalhe(im).save(pasta / "02_detalhe.jpg", quality=95, subsampling=0)
        mp = MEDIDAS / f"{sku}.json"
        if not mp.exists():
            mp.write_text(json.dumps(modelo_medidas(sku, r["nome"]), ensure_ascii=False, indent=1), encoding="utf-8")
        dados = json.loads(mp.read_text(encoding="utf-8"))
        if completo(dados):
            tabela_medidas(dados).save(pasta / "03_medidas.jpg", quality=95, subsampling=0)
            estado = "medidas OK (03_medidas.jpg gerada)"
        else:
            (pasta / "03_medidas.jpg").unlink(missing_ok=True)
            estado = f"FALTAM MEDIDAS -> preencher marketplaces/medidas/{sku}.json"
        print(f"{sku}  {r['nome']}: capa + detalhe prontos | {estado}")


if __name__ == "__main__":
    main()
