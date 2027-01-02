"""Agenda diaria do Instagram: UM post por hora, das 08:00 as 21:00, por categoria, em ciclo continuo.

Cada dia tem 14 posts (um por hora, 08:00 a 21:00; nada depois das 21:00 nem antes das 08:00), cada post e uma peca,
em story ou feed (feeds as 12:00 e 20:00; aos domingos as 10:00 e 18:00; o resto e story):
    5 blusas, 4 vestidos, 2 calcas, 2 conjuntos & coletes e 1 saia (dias pares) ou 1 trico (dias impares).
Reels e carrosseis continuam como posts extras (nao entram nessa conta e nao sao tocados aqui).

O que o robo faz a cada ciclo (ciclo.sh chama `--auto --executar`):
  1. PREENCHE LACUNAS: qualquer hora livre de hoje em diante (por exemplo, porque a peca saiu do site e o post foi
     cancelado) recebe uma peca da categoria que ainda falta naquele dia.
  2. ESTENDE: se a fila programada acabar em menos de DIAS_ADIANTE_AUTO dias, programa mais 30 dias.
Pecas novas do site entram primeiro no rodizio da categoria (e sincronizar_catalogo coloca a nova no 1o horario livre da
categoria). So usa instagram/catalogo_visto.json (nao precisa de planilha mestre nem do Supabase) e reaproveita as artes
que ja existem em instagram/midia/{stories,feed}; baixa foto e gera arte so do que faltar.

Manual:
    python -I -X utf8 ferramentas/agenda_diaria.py --inicio 2026-12-19 --fim 2026-12-31 --remontar [--executar]
"""
import sys, argparse, datetime as dt
from pathlib import Path
from collections import Counter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import base
import sincronizar_catalogo as sc

ROOT, FILA, STATUS, VISTO = sc.ROOT, sc.FILA, sc.STATUS, sc.VISTO
MIX = {"Blusas": 5, "Vestidos": 4, "Calças": 2, "Conjuntos & Coletes": 2}   # + 1 saia/trico por dia = 14
HORAS = list(range(8, 22))
FEEDS_H, FEEDS_DOM_H = (12, 20), (10, 18)
ROTACAO_FEED = ["Vestidos", "Blusas", "Calças", "Vestidos", "Conjuntos & Coletes", "Blusas", "Saias", "Vestidos", "Blusas", "Tricôs"]
NOMES_CAT = list(MIX) + ["Saias", "Tricôs"]
DIAS_ADIANTE_AUTO = 3
DIAS_AUTO = 30
DIAS_NOVA = 14
FOLGA_MIN = 15
INATIVOS = ("cancelado",)


def mix_do_dia(data):
    m = dict(MIX)
    m["Saias" if data.toordinal() % 2 == 0 else "Tricôs"] = 1
    return m


def pecas_ativas():
    visto = sc.ler_json(VISTO, None) or sys.exit("sem instagram/catalogo_visto.json")
    return {p["sku"]: dict(p, idp=idp) for idp, p in visto["pecas"].items()
            if p.get("situacao", "ativa") == "ativa" and not p.get("pendente") and p.get("preco_por")}


def ordem_categorias(cats, deslocamento):
    """Embaralha as categorias sem repetir a mesma duas vezes seguidas (guloso: a mais frequente que nao e a anterior)."""
    restante, saida, ant = Counter(cats), [], None
    for i in range(len(cats)):
        ordem = sorted((c for c in restante if restante[c] > 0),
                       key=lambda c: (c == ant, -restante[c], (NOMES_CAT.index(c) + deslocamento + i) % len(NOMES_CAT)))
        saida.append(ordem[0]); restante[ordem[0]] -= 1; ant = ordem[0]
    return saida


def agora_local():
    return sc.agora_utc() - dt.timedelta(hours=sc.base_calendario().UTC_OFFSET_H)   # local = UTC - 3


def preencher(inicio, fim, executar, remontar=False):
    """Garante um post por hora entre inicio e fim. remontar=True antes remove os stories/feeds ainda nao publicados."""
    import midia
    cal = sc.base_calendario()
    pecas = pecas_ativas()
    fila = sc.ler_json(FILA, [])
    status = sc.ler_json(STATUS, {})
    corte = agora_local() + dt.timedelta(minutes=FOLGA_MIN)

    def quando(it):
        return dt.datetime.fromisoformat(f"{it['data']}T{it['hora_local']}")

    def ativo(it):
        return status.get(it["id"], {}).get("status") not in INATIVOS

    if remontar:
        fila = [it for it in fila if not (it["tipo"] in ("story", "feed") and it["id"] not in status
                                          and it.get("status", "pronto") == "pronto"
                                          and str(inicio) <= it["data"] <= str(fim) and quando(it) >= corte)]
    ultima, uso = {}, Counter()
    for it in fila:
        if it["tipo"] in ("story", "feed") and len(it["skus"]) == 1 and ativo(it):
            k = (it["skus"][0], it["tipo"])
            ultima[k] = max(ultima.get(k, ""), it["data"]); uso[k] += 1
    por_cat = {}
    for sku, p in pecas.items():
        por_cat.setdefault(p["categoria"], []).append(sku)
    tem_feed = {s for s in pecas if (midia.FEED_DIR / f"{s}.jpg").exists()}
    novos, n_feed = [], 0
    resumo = Counter()
    dia = inicio
    while dia <= fim:
        do_dia = [it for it in fila if it["data"] == str(dia) and ativo(it)]
        horas_ocupadas = {int(it["hora_local"][:2]) for it in do_dia
                           if it["tipo"] in ("story", "feed", "reel", "carrossel") and it.get("status", "pronto") == "pronto"}
        livres = [h for h in HORAS if h not in horas_ocupadas and dt.datetime.combine(dia, dt.time(h)) >= corte]
        if livres:
            usados_hoje = {s for it in do_dia for s in it["skus"]}
            ja = Counter(pecas[s]["categoria"] for it in do_dia if it["tipo"] in ("story", "feed") for s in it["skus"] if s in pecas)
            falta = [c for c, n in mix_do_dia(dia).items() for _ in range(max(0, n - ja[c]))]
            while len(falta) < len(livres):          # sobraram horas (ex.: item de categoria fora do mix): gira as 4 principais
                falta.append(NOMES_CAT[(dia.toordinal() + len(falta)) % 4])
            falta = ordem_categorias(falta, dia.toordinal())
            hs_feed = FEEDS_DOM_H if dia.weekday() == 6 else FEEDS_H

            def escolher(c, t):
                cand = [s for s in por_cat.get(c, []) if s not in usados_hoje and (t == "story" or s in tem_feed)]
                if not cand:
                    return None
                nova = lambda x: bool(pecas[x].get("cadastro")) and (str(dia - dt.timedelta(days=DIAS_NOVA)) <= pecas[x]["cadastro"][:10])
                s = min(cand, key=lambda x: (not (nova(x) and uso[(x, t)] == 0), ultima.get((x, t), ""), uso[(x, t)], x))
                usados_hoje.add(s); ultima[(s, t)] = str(dia); uso[(s, t)] += 1
                return s

            for h in livres:
                tipo = "feed" if h in hs_feed else "story"
                cat = falta.pop(0) if falta else NOMES_CAT[0]
                if tipo == "feed":                    # o feed segue a rotacao de categorias, se a categoria ainda falta no dia
                    alvo = ROTACAO_FEED[(2 * dia.toordinal() + hs_feed.index(h)) % len(ROTACAO_FEED)]
                    if alvo != cat and alvo in falta:
                        falta.remove(alvo); falta.insert(0, cat); cat = alvo
                sku = escolher(cat, tipo)
                if not sku and tipo == "feed":
                    tipo, sku = "story", escolher(cat, "story")
                if not sku:
                    sku = next((x for c in NOMES_CAT if c != cat for x in [escolher(c, tipo)] if x), None)
                if not sku:
                    continue
                p = pecas[sku]
                arq = (midia.FEED_DIR if tipo == "feed" else midia.STORY_DIR) / f"{sku}.jpg"
                leg = ""
                try:
                    if not arq.exists() or tipo == "feed":
                        r = sc.montar_linha(sku, p, p["idp"])
                        if not arq.exists():
                            arq = midia.arte_feed(r) if tipo == "feed" else midia.arte_story(r)
                        if tipo == "feed":
                            leg = cal.legenda_single(r, n_feed); n_feed += 1
                except Exception as e:      # uma peca com problema nao pode travar a fila inteira: pula e usa outra
                    print(f"agenda_diaria: AVISO peca {sku} pulada ({type(e).__name__}: {e})")
                    por_cat[p["categoria"]] = [x for x in por_cat.get(p["categoria"], []) if x != sku]
                    tem_feed.discard(sku)
                    continue
                hora = f"{h:02d}:00"
                novos.append(dict(
                    id=f"{dia}_{h:02d}00_{tipo}_{sku}", data=str(dia), hora_local=hora, publicar_em_utc=cal.utc_str(dia, hora),
                    plataforma="instagram", tipo=tipo, skus=[sku], titulo=("Peça: " if tipo == "feed" else "Story: ") + p["nome"],
                    arquivos=[str(arq.relative_to(ROOT)).replace("\\", "/")], legenda=leg, status="pronto"))
                resumo[(str(dia), p["categoria"])] += 1
        dia += dt.timedelta(days=1)
    if executar and (novos or remontar):
        fila = sorted(fila + novos, key=lambda it: (it["data"], it["hora_local"], it["tipo"]))
        ids = [it["id"] for it in fila]
        assert len(ids) == len(set(ids)), "ids duplicados; nada gravado"
        sc.gravar_json(FILA, fila)
    return novos, resumo


def auto(executar):
    """Roda a cada ciclo: preenche lacunas de hoje em diante e estende a fila quando ela esta acabando."""
    hoje = agora_local().date()
    fila = sc.ler_json(FILA, [])
    datas = [it["data"] for it in fila if it["tipo"] in ("story", "feed")]
    ultima = dt.date.fromisoformat(max(datas)) if datas else hoje
    fim = max(ultima, hoje + dt.timedelta(days=DIAS_ADIANTE_AUTO))
    if ultima < hoje + dt.timedelta(days=DIAS_ADIANTE_AUTO):
        fim = max(ultima, hoje) + dt.timedelta(days=DIAS_AUTO)       # estende em bloco de 30 dias
    novos, _ = preencher(hoje, fim, executar)
    if novos:
        print(f"agenda_diaria: {len(novos)} post(s) programado(s) ate {fim} (preenchimento de lacunas/extensao)")
    return 0


def inserir_nova(fila, status, sku, categoria, itens, agora_utc, nome=None):
    """Peca nova do site: ocupa o 1o horario livre da mesma categoria (story e, se couber, feed) no lugar da peca que la estava.
    itens: lista de (tipo, caminho_arte_relativo, legenda). Mantem um post por hora e a quantidade por categoria no dia."""
    pecas = pecas_ativas()
    limite = (agora_utc + dt.timedelta(minutes=sc.MARGEM_MIN)).strftime("%Y-%m-%dT%H:%M:%SZ")
    feitos = []
    for tipo, arq, leg in itens:
        cand = [it for it in fila if it["tipo"] == tipo and it["id"] not in status and it.get("status", "pronto") == "pronto"
                and it["publicar_em_utc"] > limite and len(it["skus"]) == 1 and "_novo_" not in it["id"]]
        cand.sort(key=lambda it: (pecas.get(it["skus"][0], {}).get("categoria") != categoria, it["data"], it["hora_local"]))
        if not cand:
            continue
        it = cand[0]
        it.update(skus=[sku], titulo=f"Novidade: {nome or sku}", arquivos=[arq], legenda=leg,
                  id=f"{it['data']}_{it['hora_local'].replace(':', '')}_{tipo}_novo_{sku}")
        feitos.append((tipo, it["data"], it["hora_local"]))
    return feitos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inicio"); ap.add_argument("--fim")
    ap.add_argument("--auto", action="store_true")
    ap.add_argument("--remontar", action="store_true", help="remove antes os stories/feeds nao publicados do periodo")
    ap.add_argument("--executar", action="store_true")
    a = ap.parse_args()
    if a.auto:
        return auto(a.executar)
    novos, total = preencher(dt.date.fromisoformat(a.inicio), dt.date.fromisoformat(a.fim), a.executar, a.remontar)
    print(f"{len(novos)} post(s) {'gravados' if a.executar else '(simulacao)'}")
    por_dia = {}
    for (d, c), n in sorted(total.items()):
        por_dia.setdefault(d, {})[c] = n
    for d, m in por_dia.items():
        print(d, sum(m.values()), dict(m))


if __name__ == "__main__":
    sys.exit(main() or 0)
