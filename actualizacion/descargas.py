"""Rehace los CSV descargables de datos/ que cambian con la legislatura en curso."""
import collections, csv, json, os, re

RN = {'C': 'Presidencia', 'V': 'Vicepresidencia', 'O': 'Copresidencia', 'Q': 'Cuestor', 'T': 'Tesorería', 'B': 'Mesa', 'M': 'Titular', 'S': 'Suplente'}
ST = {'i': 'titular', 's': 'sustituto', 'd': 'designado en 1986'}
nom = lambda m: m[2] + ' ' + re.sub(r'^De(l| la| los)?(?= )', lambda x: x[0].lower(), m[1])
iso = lambda s: '-'.join(reversed([p.zfill(2) for p in s.split('/')])) if s else ''
f8 = lambda n: f'{str(n)[:4]}-{str(n)[4:6]}-{str(n)[6:]}' if n else ''
base = lambda p: re.sub(r' \(.*?\)', '', p.split(' → ')[0])


def rehacer(R, M, VO, es, v, AF, PT, orgl, C, avisar=print):
    D = os.path.join(R, 'datos'); B = os.path.join(R, 'actualizacion', 'base'); FI = {}
    MM = {m[0]: m for m in M}

    def w(name, head, rows):
        p = os.path.join(D, name)
        with open(p, 'w', newline='', encoding='utf-8-sig') as h:
            c = csv.writer(h, delimiter=';'); c.writerow(head); k = 0
            for r in rows: c.writerow(r); k += 1
        FI[name] = [k, os.path.getsize(p)]

    w('eurodiputados.csv', ['id_parlamento', 'nombre', 'apellidos', 'nombre_anterior_en_registro', 'legislaturas'],
      ([m[0], m[2], m[1], m[5] if len(m) > 5 and m[5] else '', ' '.join(m[3])] for m in sorted(M, key=lambda m: m[1])))
    REG = json.load(open(os.path.join(B, 'registro_original.json'), encoding='utf-8'))

    def man():
        for m in sorted(M, key=lambda m: m[1]):
            for t, x in m[3].items():
                e = m[4].get(t)
                yield [m[0], nom(m), t, base(x[0]), x[0] if x[0] != base(x[0]) else '', REG.get(f'{m[0]}-{t}', x[0]), x[4], x[1],
                       ' | '.join(f'{g} desde {iso(f)}' for g, f in x[6]), ST[x[2]], iso(x[3]), iso(x[5])] + \
                      ([e[0], e[1], e[2], e[3], e[0] - e[1] - e[2] - e[3], '' if e[4] is None else e[4]] if e else [''] * 6)
    w('mandatos.csv', ['id_parlamento', 'nombre', 'legislatura', 'partido', 'detalle_partido', 'partido_en_el_registro', 'candidatura', 'grupo_europeo',
                       'cambios_de_grupo', 'condicion', 'desde', 'hasta', 'votaciones_nominales', 'a_favor', 'en_contra', 'abstencion', 'no_voto', 'pct_con_su_grupo'], man())

    # partidos: nombres guardados; uno nuevo entra con sus siglas y se avisa
    info = json.load(open(os.path.join(B, 'info.json'), encoding='utf-8'))
    SIG = {x[0]: x[1:5] for x in info['siglas']}
    use = collections.defaultdict(set); ppl = collections.defaultdict(set)
    for m in M:
        for t, x in m[3].items():
            for q in x[0].split(' → '):
                b = re.sub(r' \(.*?\)', '', q)
                if b != 'independiente': use[b].add(int(t)); ppl[b].add(m[0])
    for k in use:
        if k not in SIG:
            SIG[k] = [k, k, '', '']; avisar(f'Partido nuevo «{k}»: añade su nombre completo en actualizacion/base/info.json (siglas).')
    SL = [[k, *SIG[k], sorted(use[k]), len(ppl[k])] for k in sorted(use, key=lambda k: (-len(ppl[k]), k))]
    w('partidos.csv', ['siglas', 'nombre', 'nombre_en', 'nota', 'nota_en', 'legislaturas', 'personas'],
      ([a, b, c, d, e, ' '.join(map(str, f)), g] for a, b, c, d, e, f, g in SL))
    info['siglas'] = SL; json.dump(info, open(os.path.join(B, 'info.json'), 'w', encoding='utf-8'), ensure_ascii=False)

    w('cargos-y-comisiones.csv', ['id_parlamento', 'nombre', 'legislatura', 'organo_sigla', 'organo_es', 'organo_en', 'papel', 'desde', 'hasta'],
      ([i, nom(MM[int(i)]), t, orgl[o][0], orgl[o][1], orgl[o][3], RN[r], f8(a), f8(b)] for i in C if int(i) in MM for t in C[i] for o, r, a, b in C[i][t]))

    filas = []
    for f in ('votos.json', 'votos-2009-2019.json', 'votos-1994-2009.json'):
        d = VO if f == 'votos.json' else json.load(open(os.path.join(D, f), encoding='utf-8'))
        filas += d[1:]
    filas.sort(key=lambda r: r[2], reverse=True)
    w('votaciones-principales.csv', ['id_votacion', 'legislatura', 'fecha', 'titulo_es', 'titulo_en', 'referencia', 'camara_a_favor', 'camara_en_contra', 'camara_abstencion', 'resultado'],
      ([r[0], r[1], r[2], r[3] if len(r) > 11 and r[11] == 1 else '', r[10] if len(r) > 10 else r[3], r[4], r[5], r[6], r[7],
        {'ADOPTED': 'aprobada', 'REJECTED': 'rechazada'}.get(r[8], '')] for r in filas))

    K = {'FOR': 'f', 'AGAINST': 'c', 'ABSTENTION': 'a', 'DID_NOT_VOTE': 'n'}
    vv = v.set_index('id'); p = es.pivot_table(index='vote_id', columns='member_id', values='position', aggfunc='first')
    o = sorted(p.index, key=lambda i: str(vv.timestamp[i])); p = p.loc[o]
    w('votos-nominales-10.csv', ['id_votacion', 'fecha'] + [str(c) for c in p.columns],
      ([i, str(vv.timestamp[i])[:10]] + [K.get(x, '') if isinstance(x, str) else '' for x in r] for i, r in zip(p.index, p.values)))

    def af():
        for t, (ids, tri) in AF.items():
            k = 0
            for a in range(len(ids)):
                for b in range(a + 1, len(ids)):
                    if tri[k + 1]: yield [t, ids[a], nom(MM[ids[a]]), ids[b], nom(MM[ids[b]]), tri[k] / 10, tri[k + 1]]
                    k += 2
    w('coincidencia-eurodiputados.csv', ['legislatura', 'id_a', 'nombre_a', 'id_b', 'nombre_b', 'pct_coincidencia', 'votaciones_en_comun'], af())

    def pp():
        for t, d in PT.items():
            k = 0; q = d['p']
            for a in range(len(q)):
                for b in range(a + 1, len(q)):
                    if d['m'][k + 1]: yield [t, q[a][0], q[b][0], d['m'][k] / 10, d['m'][k + 1]]
                    k += 2
    w('coincidencia-partidos.csv', ['legislatura', 'partido_a', 'partido_b', 'pct_coincidencia', 'votaciones_en_comun'], pp())
    w('delegaciones-y-grupos.csv', ['legislatura', 'partido', 'grupo_europeo', 'eurodiputados', 'votaciones_comparables', 'distinto_que_su_grupo', 'voto_opuesto',
                                    'pct_unidad_interna', 'principales_comparables', 'principales_distinto'],
      ([t, d['p'][x[0]][0], x[1], x[2], x[3], x[4], x[5], x[6] / 10, x[7], len(x[8])] for t, d in PT.items() for x in d['d']))
    for t in range(2, 10):
        n = f'votos-nominales-{t}.csv'; p = os.path.join(D, n)
        if os.path.exists(p):
            with open(p, encoding='utf-8-sig') as h: FI[n] = [sum(1 for _ in h) - 1, os.path.getsize(p)]
    return FI
