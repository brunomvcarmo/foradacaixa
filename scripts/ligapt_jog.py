"""Fora da Caixa — jogadores da Liga Portuguesa por clube e época → ligapt_jog.json (categoria "ligapt", per "recente").

Fonte: Transfermarkt (salimt/football-datasets), a mesma de scripts/nacionalidades.py. Só as épocas 2019/20 a 2024/25:
de 2019/20 em diante o número de jogadores de cada clube por época está completo; antes faltam jogadores
(ex.: o Braga de 2018/19 só tem 19). "Jogou" = entrou em campo pelo menos uma vez no campeonato.
- "Um jogador que jogou pelo <clube> na 1.ª Liga <época>" e "… que marcou pelo <clube> na 1.ª Liga <época>";
- golos na 1.ª Liga de 2019/20 a 2024/25 (vários limites), por clube e numa só época; portugueses e estrangeiros;
- jogou em 3+ clubes da 1.ª Liga; jogou por dois clubes (pares dos maiores); guarda-redes.
Também escreve clubes_epoca.json: o mesmo para os grandes clubes estrangeiros (categoria "ligas").
Uso: python3 scripts/ligapt_jog.py
"""
import csv, itertools, json, os, re, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nacionalidades as N

SAIDA = os.path.join(N.AQUI, '..', 'ligapt_jog.json')
EPS = ['19/20', '20/21', '21/22', '22/23', '23/24', '24/25']
PER = 'entre 2019/20 e 2024/25'
SUB = 'Segundo o Transfermarkt: só jogos da 1.ª Liga (entrou em campo pelo menos uma vez)'
GRANDES = ['Benfica', 'FC Porto', 'Sporting', 'Braga', 'Vitória de Guimarães']
FEM = set()


def epoca(e): return f'20{e[:2]}/{e[3:]}'


def main():
    N.baixar()
    J = defaultdict(lambda: [0, 0])   # (pid, clube, época) → [jogos, golos]
    with open(os.path.join(N.CACHE, 'perf.csv'), encoding='utf8') as f:
        for r in csv.DictReader(f):
            if r['competition_id'] != 'PO1' or r['season_name'] not in EPS: continue
            try: n = int(float(r['nb_on_pitch'] or 0)); g = int(float(r['goals'] or 0))
            except ValueError: continue
            if n <= 0: continue
            c = N.CLUBE.get(r['team_name']);
            if not c: sys.exit('clube sem nome: ' + r['team_name'])
            v = J[(r['player_id'], c, r['season_name'])]; v[0] += n; v[1] += g
    nome, nac, pos = {}, {}, {}
    with open(os.path.join(N.CACHE, 'prof.csv'), encoding='utf8') as f:
        for r in csv.DictReader(f):
            nome[r['player_id']] = re.sub(r'\s*\(\d+\)$', '', r['player_name']).strip() or N.nome_do_slug(r['player_id'], r['player_slug'], r['name_in_home_country'])
            nac[r['player_id']] = r['citizenship'].split('  ')[0].strip(); pos[r['player_id']] = r['main_position']
    ids = {k[0] for k in J}
    falta = ids - set(nome)
    print('jogadores', len(ids), 'sem perfil', len(falta))
    perguntas, vistos = [], set()

    def junta(qid, txt, sub, itens, mn=5, mx=60):
        """itens: [(pid, detalhe, peso)]; não entra se faltar o nome de alguém"""
        if qid in vistos: sys.exit('id repetido ' + qid)
        if any(p not in nome for p, _, _ in itens): print('  sem nome:', qid); return
        r, ja = [], set()
        for p, t, _ in sorted(itens, key=lambda x: -x[2]):
            k = N.norm(nome[p])
            if k not in ja: ja.add(k); r.append([nome[p], t])
        if mn <= len(r) <= mx: vistos.add(qid); perguntas.append({'id': qid, 'cat': 'ligapt', 'per': 'recente', 'tipo': 'jogador', 'txt': txt, 'sub': sub, 'r': r})

    clubes = sorted({c for _, c, _ in J})
    pl = lambda n, s: f'{n} {s}' + ('s' if n != 1 else '')
    # por clube e época
    for c in clubes:
        for e in EPS:
            js = [(p, v) for (p, cc, ee), v in J.items() if cc == c and ee == e]
            if not js: continue
            junta(f'lpj-{N.norm(c)[:12]}-{e[:2]}', f'Um jogador que jogou pelo {c} na 1.ª Liga {epoca(e)}', SUB,
                  [(p, f'{pl(v[0], "jogo")} · {pl(v[1], "golo")}', v[0]) for p, v in js], mn=12, mx=60)
            gs = [(p, v) for p, v in js if v[1] > 0]
            junta(f'lpg-{N.norm(c)[:12]}-{e[:2]}', f'Um jogador que marcou pelo {c} na 1.ª Liga {epoca(e)}', 'Segundo o Transfermarkt: pelo menos um golo na 1.ª Liga',
                  [(p, pl(v[1], 'golo'), v[1] * 100 + v[0]) for p, v in gs], mn=6, mx=40)
    # totais 2019/20 a 2024/25
    tot = defaultdict(lambda: [0, 0]); porc = defaultdict(lambda: defaultdict(lambda: [0, 0])); clubs_de = defaultdict(set)
    for (p, c, e), v in J.items():
        tot[p][0] += v[0]; tot[p][1] += v[1]; porc[c][p][0] += v[0]; porc[c][p][1] += v[1]; clubs_de[p].add(c)
    def limites(qid, txt, sub, d, lims, mn=6, mx=40, filtro=lambda p: True):
        for lim in lims:
            sel = [(p, v) for p, v in d.items() if v[1] >= lim and filtro(p)]
            if mn <= len(sel) <= mx:
                junta(qid.format(lim=lim), txt.format(lim=lim), sub, [(p, f'{v[1]} golos · {v[0]} jogos', v[1]) for p, v in sel], mn=mn, mx=mx); return
    SG = f'Segundo o Transfermarkt: golos só na 1.ª Liga, {PER}'
    for lims, k in [([60, 50], 'a'), ([45, 40, 35], 'b'), ([30, 25], 'c')]:   # três perguntas com limites diferentes
        limites(f'lpt-g{k}-{{lim}}', f'Um jogador que marcou pelo menos {{lim}} golos na 1.ª Liga {PER}', SG, tot, lims, mn=5, mx=45)
    limites('lpt-gpt-{lim}', f'Um português que marcou pelo menos {{lim}} golos na 1.ª Liga {PER}', SG + ' (nacionalidade desportiva)', tot, [40, 35, 30, 25, 20], filtro=lambda p: nac.get(p) == 'Portugal')
    limites('lpt-gbr-{lim}', f'Um brasileiro que marcou pelo menos {{lim}} golos na 1.ª Liga {PER}', SG + ' (nacionalidade desportiva)', tot, [30, 25, 20, 15], filtro=lambda p: nac.get(p) == 'Brazil')
    for c in GRANDES + ['Rio Ave', 'Famalicão', 'Gil Vicente', 'Boavista', 'Moreirense', 'Santa Clara', 'Estoril', 'Arouca', 'Casa Pia', 'Portimonense']:
        if c in porc:
            limites(f'lpc-{N.norm(c)[:12]}-{{lim}}', f'Um jogador que marcou pelo menos {{lim}} golos pelo {c} na 1.ª Liga {PER}', SG, porc[c], [40, 30, 25, 20, 15, 12, 10, 8, 6, 5], mn=6, mx=30)
    # numa só época
    for lim, mx in [(20, 25), (15, 30)]:
        sel = [(p, c, e, v) for (p, c, e), v in J.items() if v[1] >= lim]
        junta(f'lpe-{lim}', f'Um jogador que marcou {lim} ou mais golos numa só época da 1.ª Liga ({PER})', 'Segundo o Transfermarkt: golos só na 1.ª Liga',
              [(p, f'{v[1]} golos · {c} {epoca(e)}', v[1]) for p, c, e, v in sel], mn=5, mx=mx)
    # carreiras dentro da Liga
    tres = [p for p, cs in clubs_de.items() if len(cs) >= 3]
    junta('lpt-3clubes', f'Um jogador que jogou por 3 ou mais clubes diferentes na 1.ª Liga {PER}', SUB,
          [(p, ' · '.join(sorted(clubs_de[p])), len(clubs_de[p]) * 1000 + tot[p][0]) for p in tres], mn=10, mx=150)
    for a, b in itertools.combinations(GRANDES, 2):
        sel = [p for p, cs in clubs_de.items() if a in cs and b in cs]
        junta(f'lp2-{N.norm(a)[:8]}-{N.norm(b)[:8]}', f'Um jogador que jogou pelo {a} e pelo {b} na 1.ª Liga {PER}', SUB,
              [(p, f'{a} {porc[a][p][0]} · {b} {porc[b][p][0]}', porc[a][p][0] + porc[b][p][0]) for p in sel], mn=5, mx=40)
    gr = [p for p in tot if pos.get(p) == 'Goalkeeper']
    junta('lpt-gr-60', f'Um guarda-redes com pelo menos 60 jogos na 1.ª Liga {PER}', SUB, [(p, pl(tot[p][0], 'jogo'), tot[p][0]) for p in gr if tot[p][0] >= 60], mn=8, mx=50)
    for c in GRANDES:
        sel = [p for p in porc[c] if pos.get(p) == 'Goalkeeper']
        junta(f'lpt-gr-{N.norm(c)[:10]}', f'Um guarda-redes que jogou pelo {c} na 1.ª Liga {PER}', SUB, [(p, pl(porc[c][p][0], 'jogo'), porc[c][p][0]) for p in sel], mn=5, mx=20)
    with open(SAIDA, 'w', encoding='utf8', newline='\n') as f:
        json.dump({'fonte': 'Transfermarkt (salimt/football-datasets, out. 2025)', 'perguntas': perguntas}, f, ensure_ascii=False, separators=(',', ':'))
    from collections import Counter
    print(len(perguntas), 'perguntas', Counter(q['id'].split('-')[0] for q in perguntas))


# ---------- grandes clubes estrangeiros: quem jogou / marcou por eles no campeonato, época a época → clubes_epoca.json (categoria "ligas")
ESTR = {'GB1': ('na Premier League', ['Manchester United', 'Manchester City', 'Liverpool', 'Chelsea', 'Arsenal', 'Tottenham', 'Newcastle', 'Aston Villa']),
        'ES1': ('na Liga espanhola', ['Real Madrid', 'Barcelona', 'Atlético de Madrid', 'Sevilha', 'Villarreal', 'Real Sociedad']),
        'IT1': ('na Serie A', ['Juventus', 'Milan', 'Inter', 'Napoli', 'Roma', 'Lazio', 'Atalanta']),
        'L1': ('na Bundesliga', ['Bayern', 'Borussia Dortmund', 'Bayer Leverkusen', 'RB Leipzig']),
        'FR1': ('na Ligue 1', ['PSG', 'Marseille', 'Lyon', 'Monaco', 'Lille'])}


def estrangeiros():
    J = defaultdict(lambda: [0, 0])
    with open(os.path.join(N.CACHE, 'perf.csv'), encoding='utf8') as f:
        for r in csv.DictReader(f):
            L = r['competition_id']
            if L not in ESTR or r['season_name'] not in EPS: continue
            c = N.CLUBE.get(r['team_name'])
            if c not in ESTR[L][1]: continue
            try: n = int(float(r['nb_on_pitch'] or 0)); g = int(float(r['goals'] or 0))
            except ValueError: continue
            if n <= 0: continue
            v = J[(r['player_id'], L, c, r['season_name'])]; v[0] += n; v[1] += g
    nome = {}
    with open(os.path.join(N.CACHE, 'prof.csv'), encoding='utf8') as f:
        for r in csv.DictReader(f):
            nome[r['player_id']] = re.sub(r'\s*\(\d+\)$', '', r['player_name']).strip() or N.nome_do_slug(r['player_id'], r['player_slug'], r['name_in_home_country'])
    pl = lambda n, s: f'{n} {s}' + ('s' if n != 1 else '')
    perguntas = []
    def junta(qid, txt, sub, itens, mn, mx):
        if any(p not in nome for p, _, _ in itens): print('  sem nome:', qid); return
        r, ja = [], set()
        for p, t, _ in sorted(itens, key=lambda x: -x[2]):
            k = N.norm(nome[p])
            if k not in ja: ja.add(k); r.append([nome[p], t])
        if mn <= len(r) <= mx: perguntas.append({'id': qid, 'cat': 'ligas', 'tipo': 'jogador', 'txt': txt, 'sub': sub, 'r': r})
    art = lambda c: 'pela' if c in N.FEM else 'pelo'
    for L, (na, cs) in ESTR.items():
        for c in cs:
            for e in EPS:
                js = [(p, v) for (p, l, cc, ee), v in J.items() if l == L and cc == c and ee == e]
                junta(f'ce-j-{N.norm(c)[:12]}-{e[:2]}', f'Um jogador que jogou {art(c)} {c} {na} {epoca(e)}', 'Segundo o Transfermarkt: só jogos do campeonato (entrou em campo pelo menos uma vez)',
                      [(p, f'{pl(v[0], "jogo")} · {pl(v[1], "golo")}', v[0]) for p, v in js], 15, 60)
                gs = [(p, v) for p, v in js if v[1] > 0]
                junta(f'ce-g-{N.norm(c)[:12]}-{e[:2]}', f'Um jogador que marcou {art(c)} {c} {na} {epoca(e)}', 'Segundo o Transfermarkt: pelo menos um golo no campeonato',
                      [(p, pl(v[1], 'golo'), v[1] * 100 + v[0]) for p, v in gs], 6, 40)
    with open(os.path.join(N.AQUI, '..', 'clubes_epoca.json'), 'w', encoding='utf8', newline='\n') as f:
        json.dump({'fonte': 'Transfermarkt (salimt/football-datasets, out. 2025)', 'perguntas': perguntas}, f, ensure_ascii=False, separators=(',', ':'))
    print(len(perguntas), 'perguntas de clubes estrangeiros')


if __name__ == '__main__':
    main(); estrangeiros()
