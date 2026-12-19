"""Monta a agenda diaria de stories e feeds por categoria e a estende sozinha.

Meta de pecas por dia (cada peca num story ou num feed):
    5 blusas, 5 vestidos (nov/dez; 4 nos demais meses), 2 calcas, 2 conjuntos & coletes, 1 saia, 1 trico.
  = 16 pecas em nov/dez (2 feeds + 14 stories) e 15 nos demais meses (2 feeds + 13 stories).

Reels e carrosseis NAO entram na conta: sao posts extras e continuam como estao (so itens de stories e feeds sao remontados).
Pecas novas (site) continuam com prioridade: sincronizar_catalogo.priorizar_novas remaneja os primeiros horarios.

Uso:
    python -I -X utf8 ferramentas/agenda_diaria.py --inicio 2026-12-20 --fim 2026-12-31 [--executar]   # remonta (manual)
    python -I -X utf8 ferramentas/agenda_diaria.py --auto [--executar]    # roda no ciclo da nuvem: quando a fila esta
                                                                          # acabando, programa mais 30 dias
So usa instagram/catalogo_visto.json (nao precisa da planilha mestre nem do Supabase). Reaproveita as artes que ja
existem em instagram/midia/{stories,feed}; so baixa foto e gera arte do que faltar.
"""
import sys, argparse, datetime as dt
from pathlib import Path
from collections import Counter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import base
import sincronizar_catalogo as sc

ROOT, FILA, STATUS, VISTO = sc.ROOT, sc.FILA, sc.STATUS, sc.VISTO
MIX = {"Blusas": 5, "Vestidos": 4, "Calças": 2, "Conjuntos & Coletes": 2, "Saias": 1, "Tricôs": 1}
MESES_VESTIDO_EXTRA = (11, 12)     # nov/dez: 5 vestidos por dia
HORAS_STORY = [f"{h:02d}:20" for h in range(8, 22)]       # 14 stories, de hora em hora (fora dos horarios de feed/reel/carrossel)
HORAS_STORY_JAN = HORAS_STORY[:13]
FEEDS, FEEDS_DOM = ("12:00", "20:00"), ("10:30", "18:00")
ROTACAO_FEED = ["Vestidos", "Blusas", "Calças", "Vestidos", "Conjuntos & Coletes", "Blusas", "Saias", "Vestidos", "Blusas", "Tricôs"]
DIAS_ADIANTE_AUTO = 1              # --auto: estende quando a ultima data da fila ja esta a <= 1 dia de hoje
DIAS_AUTO = 30


def mix_do_dia(data):
    m = dict(MIX)
    if data.month in MESES_VESTIDO_EXTRA:
        m["Vestidos"] = 5
    return m


def estado():
    visto = sc.ler_json(VISTO, None) or sys.exit("sem instagram/catalogo_visto.json")
    pecas = {}
    for idp, p in visto["pecas"].items():
        if p.get("situacao", "ativa") == "ativa" and not p.get("pendente") and p.get("preco_por"):
            pecas[p["sku"]] = dict(p, idp=idp)
    return pecas


def historico(fila):
    ult, uso = {}, Counter()
    for it in fila:
        if it["tipo"] not in ("story", "feed") or len(it["skus"]) != 1:
            continue
        k = (it["skus"][0], it["tipo"])
        ult[k] = max(ult.get(k, ""), it["data"])
        uso[k] += 1
    return ult, uso


def ordem_historias(cats, deslocamento):
    """Embaralha as categorias do dia sem repetir a mesma duas vezes seguidas (guloso: a mais frequente que nao e a anterior)."""
    restante, saida, ant = Counter(cats), [], None
    nomes = list(MIX)
    for i in range(len(cats)):
        ordem = sorted((c for c in restante if restante[c] > 0),
                       key=lambda c: (c == ant, -restante[c], (nomes.index(c) + deslocamento + i) % len(nomes)))
        c = ordem[0]
        saida.append(c); restante[c] -= 1; ant = c
    return saida


def dias_pendentes(fila, status):
    return [it for it in fila if it["tipo"] in ("story", "feed") and it["id"] not in status]


def gerar(inicio, fim, executar, uma_vez_removendo=True):
    import midia
    cal = sc.base_calendario()
    pecas = estado()
    fila = sc.ler_json(FILA, [])
    status = sc.ler_json(STATUS, {})
    if uma_vez_removendo:     # remonta o periodo: tira stories/feeds avulsos ainda nao publicados (nao mexe em pecas novas, reels, carrosseis)
        fila = [it for it in fila
                if not (it["tipo"] in ("story", "feed") and str(inicio) <= it["data"] <= str(fim) and it["id"] not in status
                        and it.get("status", "pronto") == "pronto" and "_novo_" not in it["id"])]
    ult, uso = historico(fila)
    por_cat = {}
    for sku, p in pecas.items():
        por_cat.setdefault(p["categoria"], []).append(sku)
    tem_feed = {s for s in pecas if (midia.FEED_DIR / f"{s}.jpg").exists()}
    novos = []
    ocupados = {(it["data"], it["hora_local"]) for it in fila if status.get(it["id"], {}).get("status") != "cancelado"}
    n_feed = 0
    dia, total = inicio, Counter()
    while dia <= fim:
        wd, usados_hoje = dia.weekday(), {s for it in fila if it["data"] == str(dia) for s in it["skus"]}
        cats = [c for c, n in mix_do_dia(dia).items() for _ in range(n)]
        ordinal = dia.toordinal()
        h_feed = FEEDS_DOM if wd == 6 else FEEDS
        horas_story = HORAS_STORY if dia.month in MESES_VESTIDO_EXTRA else HORAS_STORY_JAN

        def escolher(cat, tipo):
            cand = [s for s in por_cat.get(cat, []) if s not in usados_hoje and (tipo == "story" or s in tem_feed)]
            if not cand:
                return None
            s = min(cand, key=lambda x: (ult.get((x, tipo), ""), uso[(x, tipo)], x))
            usados_hoje.add(s); ult[(s, tipo)] = str(dia); uso[(s, tipo)] += 1
            return s

        def acrescentar(tipo, hora, sku):
            for alt in (hora, hora[:2] + ":50", hora[:2] + ":05", hora[:2] + ":35"):   # horario tomado (ex.: carrossel as 20:00): usa o proximo livre
                if (str(dia), alt) not in ocupados:
                    hora = alt
                    break
            else:
                return
            ocupados.add((str(dia), hora))
            arq = midia.STORY_DIR / f"{sku}.jpg" if tipo == "story" else midia.FEED_DIR / f"{sku}.jpg"
            p = pecas[sku]
            leg = ""
            if not arq.exists() or tipo == "feed":
                r = sc.montar_linha(sku, p, p["idp"])
                if not arq.exists():
                    arq = midia.arte_story(r) if tipo == "story" else midia.arte_feed(r)
                if tipo == "feed":
                    leg = cal.legenda_single(r, n_feed)
            novos.append(dict(
                id=f"{dia}_{hora.replace(':', '')}_{tipo}_{sku}", data=str(dia), hora_local=hora,
                publicar_em_utc=cal.utc_str(dia, hora), plataforma="instagram", tipo=tipo, skus=[sku],
                titulo=("Peça: " if tipo == "feed" else "Story: ") + p["nome"],
                arquivos=[str(arq.relative_to(ROOT)).replace("\\", "/")], legenda=leg, status="pronto"))
            total[(str(dia), p["categoria"])] += 1

        # feeds: duas categorias diferentes da rotacao (se faltar peca de feed na categoria, passa para a proxima)
        restante = list(cats)
        for k, hora in enumerate(h_feed):
            alvo = ROTACAO_FEED[(2 * ordinal + k) % len(ROTACAO_FEED)]
            ordem = [alvo] + [c for c in ROTACAO_FEED if c != alvo]
            for c in ordem:
                if c in restante:
                    s = escolher(c, "feed")
                    if s:
                        restante.remove(c); acrescentar("feed", hora, s); n_feed += 1
                        break
        # stories: as demais pecas do dia
        for hora, c in zip(horas_story, ordem_historias(restante, ordinal)):
            s = escolher(c, "story") or next((escolher(o, "story") for o in MIX if o != c and por_cat.get(o)), None)
            if s:
                acrescentar("story", hora, s)
        dia += dt.timedelta(days=1)
    if executar:
        fila = sorted(fila + novos, key=lambda it: (it["data"], it["hora_local"], it["tipo"]))
        ids = [it["id"] for it in fila]
        assert len(ids) == len(set(ids)), "ids duplicados; nada gravado"
        sc.gravar_json(FILA, fila)
    return novos, total


def auto(executar):
    agora = sc.agora_utc() + dt.timedelta(hours=sc.base_calendario().UTC_OFFSET_H)
    hoje = agora.date()
    fila = sc.ler_json(FILA, [])
    ultimas = [it["data"] for it in fila if it["tipo"] in ("story", "feed")]
    ultima = dt.date.fromisoformat(max(ultimas)) if ultimas else hoje - dt.timedelta(days=1)
    if ultima > hoje + dt.timedelta(days=DIAS_ADIANTE_AUTO):
        return 0
    inicio = max(ultima + dt.timedelta(days=1), hoje + dt.timedelta(days=1))
    fim = inicio + dt.timedelta(days=DIAS_AUTO - 1)
    novos, _ = gerar(inicio, fim, executar, uma_vez_removendo=False)
    print(f"agenda_diaria: fila acabando (ultima data {ultima}); {len(novos)} post(s) de {inicio} a {fim}")
    return len(novos)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inicio"); ap.add_argument("--fim")
    ap.add_argument("--auto", action="store_true")
    ap.add_argument("--executar", action="store_true")
    a = ap.parse_args()
    if a.auto:
        return auto(a.executar)
    ini, fim = dt.date.fromisoformat(a.inicio), dt.date.fromisoformat(a.fim)
    novos, total = gerar(ini, fim, a.executar)
    print(f"{len(novos)} post(s) {'gravados' if a.executar else '(simulacao)'}")
    por_dia = {}
    for (d, c), n in sorted(total.items()):
        por_dia.setdefault(d, {})[c] = n
    for d, m in por_dia.items():
        print(d, sum(m.values()), dict(m))


if __name__ == "__main__":
    sys.exit(main() or 0)
