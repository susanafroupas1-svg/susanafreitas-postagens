# Marketplaces: preço por plataforma

Princípio: **a loja não absorve a taxa**. O líquido que sobra em cada venda = preço atual do site; o preço do marketplace é calculado de trás para frente: `(líquido + taxa fixa) / (1 − comissão)`, sempre arredondado para cima, terminando em ,90.

| Arquivo | O que é |
|---|---|
| `taxas.json` | Comissão e taxa fixa de cada marketplace. **Editar aqui** quando confirmar ou mudar uma taxa. |
| `precos_marketplace.csv` | Preço, taxa em R$, líquido e acréscimo % de cada peça em cada plataforma (abre no Excel). |
| `precos_marketplace.json` | O mesmo, em formato de máquina. |

Atualização: o robô (`ferramentas/ciclo.sh`) recalcula a cada rodada a partir de `instagram/catalogo_visto.json` (que acompanha o site). O arquivo só muda, e só gera commit, quando muda o preço de uma peça, entra/sai peça ou muda uma taxa. Manual: `python -I -X utf8 ferramentas/precos_marketplace.py`.

**Atenção:** enquanto `confirmado` for `false` em `taxas.json`, os valores são estimativas de blogs (lado conservador). Confirme no simulador do painel de cada vendedor antes de anunciar.

Não inclui custos nem margens (por isso pode ficar no GitHub). Credenciais ficam em `marketplaces.env` (fora do Git).
