"""Post de Natal 1080x1350 (feed) com quadro em dominio publico:
Gerard van Honthorst, 'Adoracao dos Pastores' (1622, Wallraf-Richartz-Museum, Colonia), via Wikimedia Commons.
Fontes Bodoni/Garamond so existem no Windows: arte gerada localmente."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

ROOT = Path(__file__).resolve().parent.parent
QUADRO = ROOT / "instagram" / "midia" / "natal" / "fonte" / "honthorst_adoracao_dos_pastores_1622.jpg"
FD = Path("C:/Windows/Fonts")
W, H = 1080, 1350
GOLD, GOLD_L, CREAM = (222, 186, 112), (250, 226, 168), (250, 240, 222)
VINHO = (52, 7, 16)


def F(nome, tam):
    return ImageFont.truetype(str(FD / nome), tam)


def quebrar(d, txt, f, largura):
    linhas, atual = [], ""
    for p in txt.split():
        t = (atual + " " + p).strip()
        if d.textlength(t, font=f) <= largura:
            atual = t
        else:
            linhas.append(atual)
            atual = p
    return linhas + [atual]


def espaco(d, y, txt, f, cor, esp, cx=540):
    larg = [d.textlength(c, font=f) for c in txt]
    tot = sum(larg) + esp * (len(txt) - 1)
    x = cx - tot / 2
    for c, l in zip(txt, larg):
        d.text((x, y), c, font=f, fill=cor)
        x += l + esp


def gerar(destino, story=False):
    H = 1920 if story else 1350
    base = Image.new("RGB", (W, H), VINHO)
    q = Image.open(QUADRO).convert("RGB")
    q = q.resize((W, round(q.height * W / q.width)), Image.LANCZOS)
    q = ImageEnhance.Contrast(q).enhance(1.04)
    y0 = 300 if story else 105
    m = Image.new("L", (W, q.height), 255)
    md = ImageDraw.Draw(m)
    for y in range(q.height):
        a = min(1.0, y / 170) * min(1.0, (q.height - y) / 250)
        md.line((0, y, W, y), fill=int(255 * a * a * (3 - 2 * a) if a < 1 else 255))
    lat = Image.new("L", (W, q.height), 255)
    ld = ImageDraw.Draw(lat)
    for x in range(W):
        a = min(1.0, x / 90, (W - x) / 90)
        ld.line((x, 0, x, q.height), fill=int(255 * a))
    from PIL import ImageChops
    m = ImageChops.multiply(m, lat)
    base.paste(q, (0, y0), m)
    cy = y0 + q.height // 2
    v = Image.new("L", (W // 6, H // 6), 0)
    ImageDraw.Draw(v).ellipse((-60 // 6, (cy - 560) // 6, (W + 60) // 6, (cy + 450) // 6), fill=255)
    v = v.filter(ImageFilter.GaussianBlur(40)).resize((W, H), Image.BICUBIC)
    escuro = Image.new("RGB", (W, H), (20, 2, 8))
    base = Image.composite(base, Image.blend(base, escuro, 0.55), v)
    d = ImageDraw.Draw(base)
    if not story:
        d.rectangle((40, 40, 1040, 1310), outline=GOLD, width=2)
        d.rectangle((52, 52, 1028, 1298), outline=GOLD, width=1)
    # story: topo (250 px) e base (380 px) ficam livres da interface do Instagram
    o = 0 if not story else 1
    ylogo, ytit, ylin, yver, yben = (78, 830, 960, 990, 1232) if not story else (262, 1085, 1215, 1245, 1500)
    espaco(d, ylogo, "SUSANA FREITAS STORE", F("BOD_R.TTF", 24), GOLD_L, 9)
    d.text((540, ytit), "Feliz Natal", font=F("BOD_I.TTF", 104), fill=CREAM, anchor="ma")
    d.line((470, ylin, 610, ylin), fill=GOLD, width=2)
    fv = F("GARAIT.TTF", 46)
    y = yver
    for l in ("“Eis que a virgem conceberá e dará à luz um filho,", "e ele será chamado pelo nome de Emanuel,", "que quer dizer: Deus conosco.”"):
        d.text((540, y), l, font=fv, fill=GOLD_L, anchor="ma")
        y += 58
    d.text((540, y + 6), "Mateus 1,23", font=F("BOD_R.TTF", 28), fill=GOLD, anchor="ma")
    d.text((540, yben), "Que o Menino Jesus abençoe o seu lar.", font=F("GARA.TTF", 34), fill=CREAM, anchor="ma")
    Path(destino).parent.mkdir(parents=True, exist_ok=True)
    base.save(destino, quality=95, subsampling=0)


if __name__ == "__main__":
    gerar(sys.argv[1], story=len(sys.argv) > 2 and sys.argv[2] == 'story')
