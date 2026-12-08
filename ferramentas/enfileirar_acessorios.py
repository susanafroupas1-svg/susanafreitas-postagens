"""Enfileira acessorios (cintos etc.) so no Instagram: gera story (1080x1920) e feed (1080x1350) e poe na fila.
NAO cadastra no catalogo do site. Itens entram como "novos" (prioridade, veja priorizar_novas em sincronizar_catalogo.py).

Uso: edite ACESSORIOS abaixo (sku, nome, preco, foto) e rode:
    python -I -X utf8 ferramentas/enfileirar_acessorios.py
Roda uma vez por acessorio: SKUs ja enfileirados sao ignorados.
"""
import sys, json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import base, midia, calendario as cal, sincronizar_catalogo as sc

ACESSORIOS = [
    dict(sku="ACE-CINTO-001", nome="Cinto com Regulagem e Fecho", preco=149.90,
         foto="marketplaces/lote_2026-12-08/cintos/CINTO_regulagem_14990.jpg",
         texto="Quatro tons, fecho dourado e regulagem para ajustar na medida certa."),
    dict(sku="ACE-CINTO-002", nome="Cinto Largo em Couro", preco=199.90,
         foto="marketplaces/lote_2026-12-08/cintos/CINTO_largo_19990.jpg",
         texto="Couro largo para marcar a cintura de vestidos, blusas longas e conjuntos."),
    dict(sku="ACE-CINTO-003", nome="Cinto Feminino Básico com Fivela Detalhe Couro", preco=79.90,
         foto="marketplaces/lote_2026-12-08/cintos/CINTO_basico_7990.jpg",
         texto="O básico que combina com tudo, com fivela dourada revestida em couro."),
]
HASHTAGS = "#cintofeminino #cinto #acessoriosfemininos #modafeminina #boutiquefeminina #modadelivery #francasp"


def legenda(a):
    return (f"{a['nome']} ✨\n\n{base.brl(a['preco'])} ou em até 3x sem juros.\n\n{a['texto']}\n\n"
            f"Prove no conforto da sua casa, em Franca/SP. Agende pelo WhatsApp {base.WHATS_DISPLAY}. "
            f"Catálogo completo: susanafreitasstore.com.br (link na bio). ✨\n\n{HASHTAGS}")


def main():
    fila = json.loads(sc.FILA.read_text(encoding="utf-8"))
    ja = {s for it in fila for s in it["skus"]}
    novos = [a for a in ACESSORIOS if a["sku"] not in ja]
    if not novos:
        print("Nada novo: todos os acessorios ja estao na fila.")
        return
    slots = sc.horarios_livres(fila, 2 * len(novos), sc.agora_utc())
    k = 0
    for a in novos:
        r = dict(sku=a["sku"], nome=a["nome"], preco_por=a["preco"], preco_de=None, selo_oportunidade=False,
                 imagem_arquivo=str(Path(base.ROOT / a["foto"])))
        for tipo, arte in (("story", midia.arte_story(r, forcar=True)), ("feed", midia.arte_feed(r, forcar=True))):
            dia, hora = slots[k]; k += 1
            fila.append(dict(id=f"{dia}_{hora.replace(':', '')}_{tipo}_novo_{a['sku']}", data=str(dia), hora_local=hora,
                             publicar_em_utc=cal.utc_str(dia, hora), plataforma="instagram", tipo=tipo, skus=[a["sku"]],
                             titulo=f"Novidade: {a['nome']}", arquivos=[str(Path(arte).relative_to(base.ROOT)).replace(chr(92), "/")],
                             legenda="" if tipo == "story" else legenda(a), status="pronto"))
            print(f"OK {a['sku']} {tipo} {dia} {hora}")
    fila.sort(key=lambda it: (it["data"], it["hora_local"], it["tipo"]))
    sc.gravar_json(sc.FILA, fila)


if __name__ == "__main__":
    main()
