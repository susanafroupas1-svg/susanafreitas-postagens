"""Gera artes (Feed 1080x1350, Stories 1080x1920, cartoes institucionais) no padrao da marca."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps
import base

ROOT = base.ROOT
MIDIA = ROOT / "instagram" / "midia"
FEED_DIR, STORY_DIR, CARD_DIR = MIDIA / "feed", MIDIA / "stories", MIDIA / "cartoes"

PEARL, ESPRESSO, MOCHA, FENDI, BORDO = (251, 248, 244), (47, 38, 34), (122, 96, 81), (217, 199, 184), (107, 45, 60)
FONTS = Path("C:/Windows/Fonts")


# Alternativas livres para Linux (GitHub Actions: apt install fonts-liberation fonts-crosextra-carlito)
_LINUX = Path("/usr/share/fonts/truetype")
_ALTERNATIVAS = {
    "georgia.ttf": _LINUX / "liberation/LiberationSerif-Regular.ttf", "georgiab.ttf": _LINUX / "liberation/LiberationSerif-Bold.ttf",
    "georgiai.ttf": _LINUX / "liberation/LiberationSerif-Italic.ttf", "calibri.ttf": _LINUX / "crosextra/Carlito-Regular.ttf",
    "calibrib.ttf": _LINUX / "crosextra/Carlito-Bold.ttf", "arial.ttf": _LINUX / "liberation/LiberationSans-Regular.ttf",
}


def fonte(nome, tam):
    for f in (nome, "georgia.ttf", "arial.ttf"):
        for caminho in (FONTS / f, _ALTERNATIVAS.get(f)):
            try:
                if caminho:
                    return ImageFont.truetype(str(caminho), tam)
            except OSError:
                continue
    return ImageFont.load_default()


SERIF, SERIF_B, SERIF_I = "georgia.ttf", "georgiab.ttf", "georgiai.ttf"
SANS, SANS_B = "calibri.ttf", "calibrib.ttf"


def texto_espacado(d, xy, txt, f, fill, espaco=6, centro_em=None):
    larguras = [d.textlength(c, font=f) for c in txt]
    total = sum(larguras) + espaco * (len(txt) - 1)
    x, y = xy
    if centro_em:
        x = centro_em - total / 2
    for c, w in zip(txt, larguras):
        d.text((x, y), c, font=f, fill=fill)
        x += w + espaco
    return total


def centralizado(d, y, txt, f, fill, largura=1080):
    w = d.textlength(txt, font=f)
    d.text(((largura - w) / 2, y), txt, font=f, fill=fill)
    return w


def quebrar(d, txt, f, largura_max):
    palavras, linhas, atual = txt.split(), [], ""
    for p in palavras:
        t = (atual + " " + p).strip()
        if d.textlength(t, font=f) <= largura_max:
            atual = t
        else:
            linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    return linhas


def abrir(row):
    return Image.open(base.CAT / row["imagem_arquivo"]).convert("RGB")


def cobrir(im, w, h, ancora_y=0.3):
    """Redimensiona para cobrir w x h (corte). ancora_y: 0=topo, 1=base."""
    r = max(w / im.width, h / im.height)
    im2 = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    x = (im2.width - w) // 2
    y = round((im2.height - h) * ancora_y)
    return im2.crop((x, y, x + w, y + h))


def fundo_desfocado(im, w, h):
    bg = cobrir(im, w, h).filter(ImageFilter.GaussianBlur(38))
    return Image.blend(bg, Image.new("RGB", (w, h), ESPRESSO), 0.38)


def _moldura(foto, w, h, raio=46):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius=raio, fill=255)
    foto = foto.copy()
    foto.putalpha(m)
    return foto


def _ajustar(im, w, h, ancora_y=0.12):
    """Foto dentro de w x h: se a proporcao for parecida, corta (cobrir); senao encaixa inteira sobre fundo desfocado."""
    r_alvo, r = w / h, im.width / im.height
    if abs(r - r_alvo) / r_alvo <= 0.12:
        return cobrir(im, w, h, ancora_y)
    base_ = fundo_desfocado(im, w, h)
    k = min(w / im.width, h / im.height)
    f = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    base_.paste(f, ((w - f.width) // 2, (h - f.height) // 2))
    return base_


def _etiqueta(d, xy, txt, f, fundo, cor, folga=(22, 9), espaco=4):
    larg = sum(d.textlength(c, font=f) for c in txt) + espaco * (len(txt) - 1)
    x, y = xy
    d.rounded_rectangle((x, y, x + larg + 2 * folga[0], y + f.size + 2 * folga[1]), radius=6, fill=fundo)
    texto_espacado(d, (x + folga[0], y + folga[1] - 2), txt, f, cor, espaco)
    return larg + 2 * folga[0]


def _preco(d, row, y, cx=540, tam=62):
    por, de = row.get("preco_por"), row.get("preco_de")
    if not por:
        return
    f_p = fonte(SERIF_B, tam)
    if de and row.get("em_promocao"):
        f_de = fonte(SANS, 36)
        t_de, t_por = f"de {base.brl(de)}", f"por {base.brl(por)}"
        w1, w2 = d.textlength(t_de, font=f_de), d.textlength(t_por, font=f_p)
        x = cx - (w1 + 34 + w2) / 2
        d.text((x, y + 16), t_de, font=f_de, fill=FENDI)
        d.line([(x, y + 40), (x + w1, y + 40)], fill=FENDI, width=3)
        d.text((x + w1 + 34, y), t_por, font=f_p, fill=PEARL)
    else:
        centralizado(d, y, base.brl(por), f_p, PEARL)


def arte_feed(row, forcar=False):
    """Feed 1080x1350: faixa superior com a marca e a etiqueta, foto inteira (fora do rosto), faixa inferior com nome e preco."""
    destino = FEED_DIR / f"{row['sku']}.jpg"
    if destino.exists() and not forcar:
        return destino
    FEED_DIR.mkdir(parents=True, exist_ok=True)
    im = abrir(row)
    W, H, TOPO, RODAPE = 1080, 1350, 96, 170
    tela = fundo_desfocado(im, W, H)
    ah = H - TOPO - RODAPE
    aw = min(W - 120, round(ah * 0.76))
    foto = _moldura(_ajustar(im, aw, ah, 0.10).convert("RGBA"), aw, ah, 30)
    x0 = (W - aw) // 2
    sombra = Image.new("RGBA", (aw + 80, ah + 80), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).rounded_rectangle((40, 44, aw + 40, ah + 44), radius=30, fill=(0, 0, 0, 125))
    tela.paste(sombra.filter(ImageFilter.GaussianBlur(20)), (x0 - 40, TOPO - 40), sombra.filter(ImageFilter.GaussianBlur(20)))
    tela.paste(foto, (x0, TOPO), foto)
    d = ImageDraw.Draw(tela)
    d.rounded_rectangle((x0 - 8, TOPO - 8, x0 + aw + 8, TOPO + ah + 8), radius=36, outline=FENDI, width=2)
    texto_espacado(d, (0, 34), "SUSANA FREITAS STORE", fonte(SANS_B, 27), PEARL, 7, centro_em=540)
    f_nome = fonte(SERIF, 46)
    nome = row["nome"]
    while d.textlength(nome, font=f_nome) > 960 and f_nome.size > 30:
        f_nome = fonte(SERIF, f_nome.size - 2)
    centralizado(d, TOPO + ah + 26, nome, f_nome, PEARL)
    por = row.get("preco_por")
    if por:
        _preco(d, row, TOPO + ah + 84, tam=44)
    if row.get("selo_oportunidade"):
        _etiqueta(d, (x0 + 22, TOPO + 22), "OPORTUNIDADE", fonte(SANS_B, 24), BORDO, PEARL)
    else:
        _etiqueta(d, (x0 + 22, TOPO + 22), "NOVIDADE", fonte(SANS_B, 24), ESPRESSO, PEARL)
    tela.save(destino, quality=92, subsampling=0)
    return destino


def arte_story(row, rotulo=None, forcar=False):
    """Story elaborado: marca no topo (nunca sobre a modelo), foto em moldura com contorno dourado, nome, preco e chamada."""
    destino = STORY_DIR / f"{row['sku']}{'_' + rotulo if rotulo else ''}.jpg"
    if destino.exists() and not forcar:
        return destino
    STORY_DIR.mkdir(parents=True, exist_ok=True)
    im = abrir(row)
    W, H = 1080, 1920
    tela = fundo_desfocado(im, W, H)
    grad = Image.new("L", (W, H), 0)
    gd = ImageDraw.Draw(grad)
    for y in range(H):   # escurece topo e base para o texto respirar
        gd.line([(0, y), (W, y)], fill=int(150 * max(0, 1 - y / 360) + 190 * max(0, (y - 1380) / 540)))
    tela = Image.composite(Image.new("RGB", (W, H), ESPRESSO), tela, grad)
    ah = 1240
    aw = min(920, round(ah * 0.76))
    x0, y0 = (W - aw) // 2, 205
    foto = _moldura(_ajustar(im, aw, ah, 0.10).convert("RGBA"), aw, ah, 46)
    sombra = Image.new("RGBA", (aw + 120, ah + 120), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).rounded_rectangle((60, 70, aw + 60, ah + 70), radius=46, fill=(0, 0, 0, 140))
    sombra = sombra.filter(ImageFilter.GaussianBlur(26))
    tela.paste(sombra, (x0 - 60, y0 - 60), sombra)
    tela.paste(foto, (x0, y0), foto)
    d = ImageDraw.Draw(tela)
    d.rounded_rectangle((x0 - 12, y0 - 12, x0 + aw + 12, y0 + ah + 12), radius=56, outline=FENDI, width=3)
    texto_espacado(d, (0, 96), "SUSANA FREITAS STORE", fonte(SANS_B, 30), PEARL, 8, centro_em=540)
    d.line([(440, 148), (640, 148)], fill=FENDI, width=2)
    if row.get("selo_oportunidade"):
        _etiqueta(d, (x0 + 26, y0 + 26), "OPORTUNIDADE", fonte(SANS_B, 26), BORDO, PEARL)
    else:
        _etiqueta(d, (x0 + 26, y0 + 26), "NOVIDADE", fonte(SANS_B, 26), ESPRESSO, PEARL)
    yb = y0 + ah + 46
    nome = row["nome"]
    f_nome = fonte(SERIF, 54)
    while d.textlength(nome, font=f_nome) > 960 and f_nome.size > 34:
        f_nome = fonte(SERIF, f_nome.size - 2)
    centralizado(d, yb, nome, f_nome, PEARL)
    _preco(d, row, yb + 76, tam=60)
    centralizado(d, yb + 168, "Agende sua visita pelo WhatsApp", fonte(SANS, 34), FENDI)
    centralizado(d, yb + 214, "Catálogo completo: susanafreitasstore.com.br", fonte(SANS_B, 30), PEARL)
    tela.save(destino, quality=92, subsampling=0)
    return destino


def cartao(nome_arquivo, titulo, corpo, largura=1080, altura=1350, rodape=True, forcar=False, esc=False, topo_extra=0):
    """Cartao de texto institucional (feed 4:5 ou story 9:16)."""
    destino = CARD_DIR / nome_arquivo
    if destino.exists() and not forcar:
        return destino
    CARD_DIR.mkdir(parents=True, exist_ok=True)
    bg, fg, ac = (ESPRESSO, PEARL, FENDI) if esc else (PEARL, ESPRESSO, MOCHA)
    im = Image.new("RGB", (largura, altura), bg)
    d = ImageDraw.Draw(im)
    safe_top = 250 if altura == 1920 else 120
    safe_bot = 380 if altura == 1920 else 200
    texto_espacado(d, (0, safe_top), "SUSANA FREITAS STORE", fonte(SANS_B, 30), ac, 8, centro_em=largura / 2)
    d.line([(largura / 2 - 60, safe_top + 58), (largura / 2 + 60, safe_top + 58)], fill=ac, width=3)
    f_t = fonte(SERIF, 86)
    linhas = quebrar(d, titulo, f_t, largura - 200)
    f_c = fonte(SANS, 44)
    linhas_c = quebrar(d, corpo, f_c, largura - 240)
    bloco = len(linhas) * 108 + 50 + len(linhas_c) * 62
    y = (safe_top + 90 + (altura - safe_bot)) / 2 - bloco / 2 + 20
    for l in linhas:
        centralizado(d, y, l, f_t, fg, largura)
        y += 108
    y += 50
    for l in linhas_c:
        centralizado(d, y, l, f_c, ac if not esc else FENDI, largura)
        y += 62
    if rodape:
        centralizado(d, altura - safe_bot + 30, f"WhatsApp {base.WHATS_DISPLAY}", fonte(SANS_B, 38), fg, largura)
        centralizado(d, altura - safe_bot + 86, "susanafreitasstore.com.br  |  link na bio", fonte(SANS, 32), ac, largura)
    im.save(destino, quality=92, subsampling=0)
    return destino


# ---------------------------------------------------------------- CARROSSEL (1080x1350)
CAR_DIR = MIDIA / "carrosseis"
CSERIF, CSERIF_I, CSERIF_B, CSANS, CSANS_B = "constan.ttf", "constani.ttf", "constanb.ttf", "corbel.ttf", "corbelb.ttf"


def _foto_cheia(im, w=1080, h=1350, ancora_y=0.12):
    """Foto cobrindo w x h; se for muito estreita/larga, usa fundo desfocado."""
    r = im.width / im.height
    if r >= 0.66:
        return cobrir(im, w, h, ancora_y)
    bg = fundo_desfocado(im, w, h)
    hh = h
    ww = round(im.width * hh / im.height)
    bg.paste(im.resize((ww, hh), Image.LANCZOS), ((w - ww) // 2, 0))
    return bg


def _degrade(tela, y0, y1, cor=ESPRESSO, maximo=235, topo=False):
    g = Image.new("L", tela.size, 0)
    gd = ImageDraw.Draw(g)
    for y in range(y0, y1):
        t = (y - y0) / (y1 - y0)
        gd.line([(0, y), (tela.width, y)], fill=int(maximo * (t if not topo else 1 - t)))
    return Image.composite(Image.new("RGB", tela.size, cor), tela, g)


def _arco(foto, w, h):
    """Recorta a foto em formato de arco (topo arredondado)."""
    f = cobrir(foto, w, h, 0.12).convert("RGBA")
    m = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(m)
    md.ellipse((0, 0, w, w), fill=255)
    md.rectangle((0, w // 2, w, h), fill=255)
    f.putalpha(m)
    return f


def carrossel(titulo, itens, pasta, bf=False, forcar=False):
    """Gera capa + 1 slide por peca + fecho. Retorna lista de caminhos."""
    saida = CAR_DIR / pasta
    arqs = [saida / "01_capa.jpg"] + [saida / f"{i + 2:02d}_{r['sku']}.jpg" for i, r in enumerate(itens)] + [saida / f"{len(itens) + 2:02d}_fecho.jpg"]
    if all(a.exists() for a in arqs) and not forcar:
        return arqs
    saida.mkdir(parents=True, exist_ok=True)
    fotos = [abrir(r) for r in itens]
    n_total = len(arqs)
    ac = BORDO if bf else MOCHA

    # --- capa: triptico + titulo
    cap = Image.new("RGB", (1080, 1350), PEARL)
    k = min(3, len(fotos))
    gap, mx = 14, 60
    pw = (1080 - 2 * mx - gap * (k - 1)) // k
    for i in range(k):
        cap.paste(cobrir(fotos[i], pw, 840, 0.12), (mx + i * (pw + gap), 120))
    d = ImageDraw.Draw(cap)
    texto_espacado(d, (0, 50), "SUSANA FREITAS STORE", fonte(CSANS_B, 26), ESPRESSO, 8, centro_em=540)
    sub = "OPORTUNIDADES SELECIONADAS" if bf else "SELEÇÃO"
    texto_espacado(d, (0, 1010), sub, fonte(CSANS_B, 28), ac, 7, centro_em=540)
    tit = titulo.replace("Seleção: ", "") if not bf else "Black Friday"
    f_t = fonte(CSERIF_I, 128)
    while d.textlength(tit, font=f_t) > 940 and f_t.size > 60:
        f_t = fonte(CSERIF_I, f_t.size - 6)
    centralizado(d, 1060, tit, f_t, ESPRESSO)
    d.line([(480, 1235), (600, 1235)], fill=ac, width=3)
    f_d = fonte(CSANS, 32)
    txt_d = "deslize para ver as peças"
    wd_ = d.textlength(txt_d, font=f_d)
    x_d = (1080 - (wd_ + 60)) / 2
    d.text((x_d, 1262), txt_d, font=f_d, fill=MOCHA)
    xa, ya = x_d + wd_ + 18, 1281      # seta desenhada (a fonte nao tem o glifo)
    d.line([(xa, ya), (xa + 36, ya)], fill=MOCHA, width=3)
    d.line([(xa + 26, ya - 9), (xa + 37, ya)], fill=MOCHA, width=3)
    d.line([(xa + 26, ya + 9), (xa + 37, ya)], fill=MOCHA, width=3)
    cap.save(arqs[0], quality=93, subsampling=0)

    # --- um slide por peca
    for i, (r, im) in enumerate(zip(itens, fotos)):
        t = _foto_cheia(im)
        t = _degrade(t, 820, 1350, ESPRESSO, 238)
        t = _degrade(t, 0, 200, ESPRESSO, 120, topo=True)
        d = ImageDraw.Draw(t)
        texto_espacado(d, (0, 56), "SUSANA FREITAS STORE", fonte(CSANS_B, 24), PEARL, 8, centro_em=540)
        d.text((1080 - 60 - d.textlength(f"{i + 2:02d} / {n_total:02d}", font=fonte(CSANS, 26)), 112), f"{i + 2:02d} / {n_total:02d}", font=fonte(CSANS, 26), fill=FENDI)
        if r.get("selo_oportunidade"):
            d.rectangle((60, 110, 310, 160), fill=BORDO)
            texto_espacado(d, (0, 121), "OPORTUNIDADE", fonte(CSANS_B, 24), PEARL, 4, centro_em=185)
        nome = r["nome"]
        f_n = fonte(CSERIF, 66)
        while d.textlength(nome, font=f_n) > 940 and f_n.size > 38:
            f_n = fonte(CSERIF, f_n.size - 2)
        centralizado(d, 1090, nome, f_n, PEARL)
        d.line([(500, 1190), (580, 1190)], fill=FENDI, width=2)
        por, de = r.get("preco_por"), r.get("preco_de")
        f_p = fonte(CSERIF_B, 62)
        if por and de and r.get("em_promocao"):
            f_de = fonte(CSANS, 36)
            t_de, t_por = f"de {base.brl(de)}", f"por {base.brl(por)}"
            w1, w2 = d.textlength(t_de, font=f_de), d.textlength(t_por, font=f_p)
            x = (1080 - (w1 + 34 + w2)) / 2
            d.text((x, 1226), t_de, font=f_de, fill=FENDI)
            d.line([(x, 1250), (x + w1, 1250)], fill=FENDI, width=3)
            d.text((x + w1 + 34, 1212), t_por, font=f_p, fill=PEARL)
        elif por:
            centralizado(d, 1212, base.brl(por), f_p, PEARL)
        t.save(arqs[i + 1], quality=93, subsampling=0)

    # --- fecho: arcos + chamada
    fe = Image.new("RGB", (1080, 1350), ESPRESSO)
    aw = 400
    ah = 640
    for j, im in enumerate(fotos[-2:] if len(fotos) >= 2 else fotos[-1:] * 2):
        x = 1080 // 2 - aw - 14 + j * (aw + 28) if True else 0
        fe.paste(_arco(im, aw, ah), (x, 150), _arco(im, aw, ah))
    d = ImageDraw.Draw(fe)
    texto_espacado(d, (0, 60), "SUSANA FREITAS STORE", fonte(CSANS_B, 26), FENDI, 8, centro_em=540)
    centralizado(d, 840, "Gostou de alguma peça?", fonte(CSERIF_I, 80), PEARL)
    centralizado(d, 950, "Agende sua visita: levamos a loja até você.", fonte(CSANS, 38), FENDI)
    d.line([(480, 1030), (600, 1030)], fill=FENDI, width=2)
    centralizado(d, 1070, f"WhatsApp {base.WHATS_DISPLAY}", fonte(CSANS_B, 46), PEARL)
    centralizado(d, 1140, "Catálogo completo: susanafreitasstore.com.br", fonte(CSANS, 34), FENDI)
    centralizado(d, 1190, "(link na bio)", fonte(CSANS, 30), MOCHA)
    fe.save(arqs[-1], quality=93, subsampling=0)
    return arqs


if __name__ == "__main__":
    rows = base.carregar()
    r = next(x for x in rows if x["em_promocao"])
    print(arte_feed(r, True), arte_story(r, forcar=True))
    r2 = next(x for x in rows if x["adequada_story"])
    print(arte_story(r2, forcar=True))
    print(cartao("teste_feed.jpg", "Experimente em casa.", "Levamos a curadoria até você. Prove com calma, no seu tempo.", forcar=True))
