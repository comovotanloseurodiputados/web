#!/usr/bin/env python3
"""Actualiza los datos de la legislatura en curso de «Cómo votan los eurodiputados españoles».

Qué hace, en este orden:
  1. Descarga la última exportación de HowTheyVote.eu (votos nominales del pleno).
  2. Rehace todo lo que depende de la 10.ª legislatura: votaciones, enmiendas, enlaces, totales de cada
     eurodiputado, coincidencias, votos contra el grupo, mapa de partidos, descargas CSV y la versión
     de todos los países (carpeta parlamento/).
  3. Pide a la API del Parlamento Europeo los títulos oficiales en español de las votaciones nuevas y
     los cargos y comisiones de los eurodiputados españoles.
  4. Detecta altas, bajas y cambios de grupo, los añade de forma provisional y los anota en aviso.md.
  5. Actualiza las cifras de la web (número de votaciones, de eurodiputados, fecha de los datos).
  6. Comprueba el resultado y solo entonces sustituye los ficheros. Si algo no cuadra, no cambia nada y
     termina con error, para que GitHub avise.

Las legislaturas anteriores no se tocan: sus datos son definitivos.

Uso:
  python3 actualizacion/actualizar.py                 descarga y actualiza
  python3 actualizacion/actualizar.py --local CARPETA usa CSV ya descargados (votes.csv, member_votes.csv...)
  python3 actualizacion/actualizar.py --sin-api       no consulta la API del Parlamento (títulos y cargos)
  python3 actualizacion/actualizar.py --prueba        hace todo y compara, pero no escribe nada
"""
import argparse, collections, csv, datetime, gzip, io, json, os, re, shutil, sys, tempfile, time, urllib.request
import numpy as np, pandas as pd

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # raíz del repositorio
B = os.path.join(R, 'actualizacion', 'base')
D = os.path.join(R, 'datos')
T, INICIO = 10, '2024-07-16'
HTV = 'https://github.com/HowTheyVote/data/releases/latest/download/'
API = 'https://data.europarl.europa.eu/api/v2'
AVISOS = []

def aviso(x):
    AVISOS.append(x); print('AVISO:', x, flush=True)

def baja(url, binario=False, intentos=5):
    for k in range(intentos):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'comovotan-actualizar/1.0'})
            with urllib.request.urlopen(req, timeout=300) as r:
                b = r.read()
                return b if binario else b.decode('utf-8')
        except Exception as e:
            if k == intentos - 1: raise
            time.sleep(10 * (k + 1))

def api(path, **q):
    q['format'] = 'application/ld+json'
    url = API + path + '?' + '&'.join(f'{k}={urllib.parse.quote(str(v))}' for k, v in q.items())
    for k in range(5):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'comovotan-actualizar/1.0'})
            with urllib.request.urlopen(req, timeout=120) as r:
                if r.status == 204: return None
                return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            if e.code in (204, 404): return None
        except Exception:
            pass
        time.sleep(5 * (k + 1))
    raise RuntimeError('La API del Parlamento no responde: ' + path)

import urllib.parse, urllib.error

# ---------------------------------------------------------------- lectura de la web
def lee_js(p):
    s = open(p, encoding='utf-8').read()
    return json.loads(s[s.index('['):s.rindex(']') + 1])

def lee(p): return json.load(open(p, encoding='utf-8'))

# ---------------------------------------------------------------- 1. datos de HowTheyVote
def htv(local):
    if local:
        src = lambda n: os.path.join(local, n)
        v = pd.read_csv(src('votes.csv')); mem = pd.read_csv(src('members.csv')); gm = pd.read_csv(src('group_memberships.csv'))
        mvf = src('member_votes.csv'); fecha = open(src('last_updated.txt')).read().strip() if os.path.exists(src('last_updated.txt')) else ''
    else:
        tmp = tempfile.mkdtemp()
        for n in ('votes.csv.gz', 'members.csv.gz', 'group_memberships.csv.gz', 'member_votes.csv.gz'):
            open(os.path.join(tmp, n), 'wb').write(baja(HTV + n, True)); print('descargado', n, flush=True)
        v = pd.read_csv(os.path.join(tmp, 'votes.csv.gz')); mem = pd.read_csv(os.path.join(tmp, 'members.csv.gz'))
        gm = pd.read_csv(os.path.join(tmp, 'group_memberships.csv.gz')); mvf = os.path.join(tmp, 'member_votes.csv.gz')
        fecha = baja(HTV + 'last_updated.txt').strip()
    v = v[v.timestamp >= INICIO].copy()
    ids = set(v.id)
    parts = [ch[ch.vote_id.isin(ids)] for ch in pd.read_csv(mvf, chunksize=2_000_000,
             usecols=['vote_id', 'member_id', 'position', 'country_code', 'group_code', 'national_party_short_label'])]
    mv = pd.concat(parts)
    return v, mv, mem, gm, fecha

# ---------------------------------------------------------------- traducción de descripciones (como en la carga inicial)
FR=[(r'Proposition de résolution commune','propuesta de resolución común'),(r'Proposition de résolution','propuesta de resolución'),(r'\(ensemble du texte\)','(texto completo)'),(r'Proposition de la Commission au Conseil','propuesta de la Comisión al Consejo'),(r'Proposition de la Commission et amendements?','propuesta de la Comisión y enmiendas'),(r'Proposition de la Commission','propuesta de la Comisión'),(r'Résolution législative','resolución legislativa'),(r'Résolution','resolución'),(r'Projet de décision du Conseil','proyecto de decisión del Consejo'),(r'Proposition de décision','propuesta de decisión'),(r'Accord provisoire','acuerdo provisional'),(r"Décision d'engager des négociations interinstitutionnelles",'decisión de iniciar negociaciones con el Consejo'),(r'Vote unique','votación única'),(r'Projet de recommandation','proyecto de recomendación'),(r'Projet commun','texto conjunto'),(r'Proposition de rejet','propuesta de rechazo'),(r'Amendements de la commission compétente - votes? séparés?','enmiendas de la comisión competente, votación por separado'),(r'Après le','después del'),(r'Avant le','antes del'),(r"Après l'",'después del '),(r"Avant l'",'antes del '),(r'considérant','considerando'),(r'Considérant','considerando'),(r'Visa','visto'),(r'Article','artículo'),(r'Annexe','anexo'),(r'Titre','título'),(r'Chapitre','capítulo'),(r'§ (\d+)/(\d+)',r'apartado \1, parte \2'),(r'§','apartado'),(r'\b[Aa]m (\d+\w*)',r'enmienda \1'),(r'Demande de vote séparé','votación por separado'),(r'Projet de budget','proyecto de presupuesto'),(r'Décision','decisión'),(r'Proposition','propuesta'),(r'Recommandation','recomendación')]
EN=[(r'\(text as a whole\)','(texto completo)'),(r'vote: ',''),(r'(.*) \(as a whole\)',r'\1 (texto completo)'),(r'as a whole','texto completo'),(r'single vote','votación única'),(r'^consent$','aprobación'),(r'^approbation$','aprobación'),(r'^report$','informe'),(r'^amended proposal$','propuesta modificada'),(r'^recommendation','recomendación'),(r'joint motion for a resolution','propuesta de resolución común'),(r'motion for a resolution','propuesta de resolución'),(r'draft legislative resolution','proyecto de resolución legislativa'),(r'legislative resolution','resolución legislativa'),(r'proposal to reject','propuesta de rechazo'),(r'proposal for a decision','propuesta de decisión'),(r'commission proposal','propuesta de la Comisión'),(r'provisional agreement','acuerdo provisional'),(r'resolution','resolución'),(r'decision','decisión'),(r'amendments? by the committee responsible','enmiendas de la comisión competente'),(r'separate votes?','votación por separado'),(r'split votes?','votación por partes'),(r'\bafter\b','después del'),(r'\bbefore\b','antes del'),(r'recital','considerando'),(r'(§|\bparagraph\b|\bpara\b)\.?','apartado'),(r'\barticle\b','artículo'),(r'\bannex\b','anexo'),(r'\bcitation\b','visto'),(r'\bamendment\b','enmienda'),(r'\bpart\b','parte'),(r'\btitle\b','título'),(r'\bintroductory part\b','parte introductoria'),(r'\bpoint\b','letra'),(r'\bthe\b ?',''),(r'\band\b','y'),(r'\bof\b','de')]
lim = lambda s: re.sub(r'\s+', ' ', str(s)).strip()
nan = lambda x: x is None or (isinstance(x, float) and x != x) or str(x).strip() in ('', 'nan', '0', 'None')
def en2es(s):
    s = lim(s)
    for a, b in EN: s = re.sub(a, b, s, flags=re.I)
    return s
def fr(s):
    s = lim(s)
    for a, b in FR: s = re.sub(a, b, s)
    s = re.sub(r' - ', ', ', s); s = s[:1].upper() + s[1:]
    return None if re.search(r'[éèàùêç]|\b(le|la|les|du|des|et|de la)\b', s) else s
def descripcion(h):
    am = not nan(h.amendment_number) or bool(re.search(r'\b[Aa]m \d', str(h.description)))
    d = fr(h.description) if not nan(h.description) else ''
    if d is None:
        an = lim(h.amendment_number) if not nan(h.amendment_number) else (re.search(r'[Aa]m (\S+)', str(h.description)) or [0, ''])[1]
        d = (f'Enmienda {an}' if am else '') + (f' ({en2es(h.amendment_subject)})' if not nan(h.amendment_subject) else '')
    return am, d

# ---------------------------------------------------------------- títulos oficiales en español
def doc_id(r):
    m = re.match(r'(RC-)?([ABC])(\d+)-(\d{4})/(\d{4})', str(r))
    if not m: return None
    return f"RC-{m[3]}-{m[5]}-{m[4]}" if m[1] else f"{m[2]}-{m[3]}-{m[5]}-{m[4]}"
def ta_id(r):
    m = re.match(r'P(\d+)_TA\((\d{4})\)(\d{4})', str(r)); return f"TA-{m[1]}-{m[2]}-{m[3]}" if m else None

def titulos_es(nuevas, sin_api):
    """nuevas: filas de votes.csv (votaciones finales sin título español guardado). Devuelve {id: título}."""
    if sin_api or not len(nuevas): return {}
    lab = {}; ent = {}; T = {}
    for d in sorted({str(x)[:10] for x in nuevas.timestamp}):
        j = api(f'/meetings/MTG-PL-{d}/vote-results', offset=0, limit=1000) or {}
        for x in j.get('data', []):
            L = x.get('activity_label') or {}; es = L.get('es'); en = L.get('en')
            if not es: continue
            for y in (x.get('based_on_a_realization_of') or x.get('inverse_consists_of') or []):
                if isinstance(y, str): lab[(d, y.split('/')[-1])] = es; lab.setdefault(y.split('/')[-1], es)
            if en: ent[(d, en.strip().lower())] = es

    def lote(path, l, n=30):
        for k in range(0, len(l), n):
            try:
                for x in (api(path + ','.join(l[k:k + n])) or {}).get('data', []):
                    t = x.get('title_dcterms') or {}
                    if not t:
                        for e in x.get('is_realized_by', []):
                            if str(e.get('language', '')).lower()[-3:].find('es') >= 0 or str(e.get('id', '')).endswith('/es'): t = {'es': (e.get('title') or {}).get('es')}
                    if t.get('es'): T[x.get('identifier') or x['id'].split('/')[-1]] = t['es']
            except Exception as e:
                print('aviso: títulos', str(e)[:120])

    def tit(h):
        d = str(h.timestamp)[:10]; x = doc_id(h.reference)
        return lab.get((d, x)) or lab.get(x) or ent.get((d, str(h.display_title).strip().lower())) or T.get(ta_id(h.texts_adopted_reference)) or T.get(x)
    lote('/adopted-texts/', sorted({ta_id(x) for x in nuevas.texts_adopted_reference if ta_id(x)}))
    falta = [h for h in nuevas.itertuples() if not tit(h)]
    lote('/plenary-documents/', sorted({doc_id(h.reference) for h in falta if doc_id(h.reference) and doc_id(h.reference)[0] in 'ABR'}))
    out = {}
    for h in nuevas.itertuples():
        t = tit(h)
        if t: out[str(h.id)] = lim(t)
    return out

# ---------------------------------------------------------------- coincidencias (mismo cálculo que la carga inicial)
def afinidad(ids, Z, W, keys, mains):
    n = len(ids); F = [(Z == k).astype(np.int32) for k in (1, 2, 3)]; V = (Z > 0).astype(np.int32)
    N = V @ V.T; G = sum(f @ f.T for f in F); tri = []
    for a in range(n):
        for b in range(a + 1, n): tri += [int(round(1000 * G[a, b] / N[a, b])) if N[a, b] else 0, int(N[a, b])]
    RB = {}
    sel = [j for j, k in enumerate(keys) if k in mains]
    for a, i in enumerate(ids):
        l = [keys[j] for j in sel if Z[a, j] > 0 and W[a, j] > 0 and Z[a, j] != W[a, j]]
        d = sum(1 for j in sel if Z[a, j] > 0 and W[a, j] > 0)
        if d: RB[str(int(i))] = [d, [int(x) for x in l][::-1]]
    return [[int(i) for i in ids], tri], RB

def maj(Z):
    c = np.stack([(Z == k).sum(0) for k in (1, 2, 3)]); m = c.max(0)
    return np.where((m > 0) & ((c == m).sum(0) == 1), c.argmax(0) + 1, 0), c

def mds(D_, w):
    n = len(D_); rng = np.random.default_rng(3); best = None
    J = np.eye(n) - 1 / n; Bm = -.5 * J @ (D_ ** 2) @ J; e, v = np.linalg.eigh(Bm); X0 = v[:, -2:] * np.sqrt(np.maximum(e[-2:], 1e-6))
    for X in [X0] + [rng.normal(size=(n, 2)) * .3 for _ in range(30)]:
        X = X.copy(); V = -w.copy(); np.fill_diagonal(V, 0); np.fill_diagonal(V, -V.sum(1)); Vi = np.linalg.pinv(V)
        for _ in range(600):
            d = np.linalg.norm(X[:, None] - X[None], axis=2); Rr = np.where(d > 1e-9, D_ / np.maximum(d, 1e-9), 0)
            Bb = -w * Rr; np.fill_diagonal(Bb, 0); np.fill_diagonal(Bb, -Bb.sum(1)); X = Vi @ Bb @ X
        d = np.linalg.norm(X[:, None] - X[None], axis=2); s = (w * (d - D_) ** 2).sum() / (w * D_ ** 2).sum()
        if best is None or s < best[0]: best = (s, X)
    return best

def partidos(ids, Z, W, keys, MM, mains):
    t = str(T); L = '.fca'
    fam = lambda p: re.sub(r' \(.*?\)', '', p.split(' → ')[0])
    ps = {}
    for r, i in enumerate(ids): ps.setdefault(fam(MM[i][3][t][0]), []).append(r)
    names = sorted(ps, key=lambda p: (-len(ps[p]), p)); P = {p: maj(Z[ps[p]])[0] for p in names}
    n = len(names); tri = []; A = np.full((n, n), np.nan); N = np.zeros((n, n))
    for a in range(n):
        for b in range(a + 1, n):
            x, y = P[names[a]], P[names[b]]; ok = (x > 0) & (y > 0); k = int(ok.sum()); g = float((x[ok] == y[ok]).mean()) if k else 0
            tri += [round(1000 * g), k]; A[a, b] = A[b, a] = g; N[a, b] = N[b, a] = k
    sel = list(range(n))
    while True:
        bad = [(sum(N[a, b] < 100 for b in sel if b != a), N[a].sum(), a) for a in sel]; w = max(bad, key=lambda z: (z[0], -z[1]))
        if w[0] == 0: break
        sel.remove(w[2])
    D_ = 1 - A[np.ix_(sel, sel)]; np.fill_diagonal(D_, 0); w = np.ones_like(D_); np.fill_diagonal(w, 0); st, X = mds(D_, w)
    so, pp = [sel.index(names.index(q)) for q in ('PSOE', 'PP')]
    v = X[pp] - X[so]; th = np.arctan2(v[1], v[0]); Rm = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]]); X = X @ Rm
    X = X - X.mean(0)
    dl = []; dg = {}
    for r, i in enumerate(ids):
        g = MM[i][3][t][1]
        if g != 'NI': dg.setdefault((fam(MM[i][3][t][0]), g), []).append(r)
    for (p, g), rs in dg.items():
        z = maj(Z[rs])[0]; c = np.stack([(W[rs] == k).sum(0) for k in (1, 2, 3)]); gm = np.where(c.max(0) > 0, c.argmax(0) + 1, 0)
        ok = (z > 0) & (gm > 0); k = int(ok.sum())
        if not k: continue
        ag = ok & (z != gm); op = ok & (((z == 1) & (gm == 2)) | ((z == 2) & (gm == 1)))
        f = (Z[rs] > 0) & (z > 0); coh = float(((Z[rs] == z) & f).sum() / f.sum())
        mi = [j for j, q in enumerate(keys) if q in mains]; mc = [j for j in mi if ok[j]]; ml = [j for j in mc if ag[j]][::-1]
        dl.append([names.index(p), g, len(rs), k, int(ag.sum()), int(op.sum()), round(1000 * coh), len(mc), [int(keys[j]) for j in ml], ''.join(L[gm[j]] for j in ml), [ids[r] for r in rs]])
    dl.sort(key=lambda d: (-d[2], d[0]))
    return {'p': [[p, len(ps[p]), [ids[r] for r in ps[p]]] for p in names], 'm': tri,
            'xy': [[sel[i], round(float(X[i, 0]), 4), round(float(X[i, 1]), 4)] for i in range(len(sel))], 's': round(float(st) ** .5, 3), 'd': dl}

# ---------------------------------------------------------------- cargos y comisiones
RO = {'CHAIR': 'C', 'CHAIR_VICE': 'V', 'CHAIR_CO': 'O', 'QUAESTOR': 'Q', 'TREASURER': 'T', 'MEMBER_BUREAU': 'B', 'MEMBER': 'M',
      'MEMBER_SUBSTITUTE': 'S', 'PRESIDENT': 'C', 'PRESIDENT_VICE': 'V'}
SUF = {'COMMITTEE_PARLIAMENTARY_SUB': (' (subcomisión)', ' (subcommittee)'), 'COMMITTEE_PARLIAMENTARY_TEMPORARY': (' (temporal)', ' (temporary)'),
       'COMMITTEE_PARLIAMENTARY_SPECIAL': (' (temporal)', ' (temporary)')}
d8 = lambda s: int(str(s)[:10].replace('-', '')) if s else 0
dia = lambda n: datetime.date(n // 10000, n // 100 % 100, n % 100)

def organo(o, cl, orgl, mp):
    """Índice en orgl de un órgano que aún no estaba en organos.json: lo busca por nombre o lo añade."""
    x = ((api(f'/corporate-bodies/{o}') or {}).get('data') or [{}])[0]
    code = str(x.get('label') or ''); al = x.get('altLabel') or {}; es = al.get('es') or code; en = al.get('en') or es
    if cl.startswith('COMMITTEE'):
        ty = 'c'; a, b = SUF.get(cl, ('', '')); es += a; en += b
    elif cl.startswith('DELEGATION'): ty, code = 'd', ''
    else:
        ty = 'g'; code = ''
        if cl in ('INTERGROUPS', 'WORKING_GROUP'): es, en = 'Intergrupo: ' + es if not es.startswith('Intergrupo') else es, 'Intergroup: ' + en
        elif cl == 'EU_POLITICAL_GROUP': es, en = 'Grupo ' + str(x.get('label') or es), str(x.get('label') or en) + ' Group'
    for k, y in enumerate(orgl):
        if y[2] == ty and y[1].lower() == es.lower() and (ty != 'c' or y[0] == code): mp[o] = k; return k
    orgl.append([code, es, ty, en]); mp[o] = len(orgl) - 1
    aviso(f'Órgano nuevo: «{es}». Se ha añadido con el nombre de la API; revísalo en datos/cargos.json si hace falta.')
    return mp[o]

def cargos_api(ids, orgl, C, sin_api):
    """Rehace la 10.ª legislatura de cargos.json con la API del Parlamento. Devuelve True si lo ha hecho."""
    if sin_api: return False
    p = os.path.join(B, 'organos.json'); mp = lee(p); cubiertos = set(mp.values())
    for i in ids:
        j = api(f'/meps/{i}') or {}
        ms = ((j.get('data') or [{}])[0]).get('hasMembership') or []
        if not ms: continue
        l = []
        for m in ms:
            o = str(m.get('organization', '')).split('/')[-1]; r = RO.get(str(m.get('role', '')).split('/')[-1])
            cl = str(m.get('membershipClassification', '')).split('/')[-1]; d = m.get('memberDuring') or {}
            a, b = d8(d.get('startDate')), d8(d.get('endDate'))
            if not r or not o or cl in ('NATIONAL_POLITICAL_GROUP', '') or (b and b < 20240716): continue
            if cl in ('INTERGROUPS', 'WORKING_GROUP', 'EU_POLITICAL_GROUP', 'GOVERNING_BODY', 'EU_INSTITUTION') and r in ('M', 'S'): continue
            k = mp[o] if o in mp else organo(o, cl, orgl, mp)
            l.append([k, r, a, b])
        l.sort(key=lambda x: (x[0], x[1], x[2])); o2 = []
        for x in l:  # tramos seguidos del mismo órgano y papel, en uno
            if o2 and o2[-1][0] == x[0] and o2[-1][1] == x[1] and o2[-1][3] and (dia(x[2]) - dia(o2[-1][3])).days <= 31:
                o2[-1][3] = x[3]
            else: o2.append(list(x))
        o2 = [x for x in o2 if not x[3] or (dia(x[3]) - dia(x[2])).days >= 21]  # sin cambios de pocos días
        viejos = [x for x in C.get(str(i), {}).get(str(T), []) if x[0] not in cubiertos]  # órganos que la API no da: se conservan
        C.setdefault(str(i), {})[str(T)] = sorted(o2 + viejos, key=lambda x: (bool(x[3]), 'COVQTBMS'.index(x[1]), x[2]))
    json.dump(mp, open(p, 'w'), indent=0)
    return True

# ---------------------------------------------------------------- principal
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--local'); ap.add_argument('--sin-api', action='store_true'); ap.add_argument('--prueba', action='store_true')
    a = ap.parse_args()
    v, mv, mem, gmem, fecha_htv = htv(a.local)
    print('votaciones de la 10.ª:', len(v), 'filas de voto:', len(mv), flush=True)
    M = lee_js(os.path.join(R, 'js', 'eurodiputados.js')); MM = {m[0]: m for m in M}
    VO = lee(os.path.join(D, 'votos.json')); VX = VO[0]
    REF = lee(os.path.join(D, 'referencias.json')); AF = lee(os.path.join(D, 'afinidad.json')); RB = lee(os.path.join(D, 'rebeldes.json'))
    PT = lee(os.path.join(D, 'partidos.json')); orgl, C = lee(os.path.join(D, 'cargos.json'))
    TIT = lee(os.path.join(B, 'titulos-es.json'))
    antes = {'principales': sum(1 for r in VO[1:] if r[1] == T)}
    t = str(T)

    # --- mayoría de cada grupo en cada votación (todos los países)
    mv = mv.copy(); mv['position'] = mv.position.astype(str); mv['group_code'] = mv.group_code.astype(str)
    g = mv[mv.position.isin(['FOR', 'AGAINST', 'ABSTENTION'])].groupby(['vote_id', 'group_code', 'position']).size().unstack(fill_value=0)
    mx = g.max(axis=1); top = g.idxmax(axis=1).astype(str); top[(g.eq(mx, axis=0).sum(axis=1) > 1)] = ''
    top = top.rename('gm').reset_index()
    es = mv[mv.country_code == 'ESP'].merge(top, on=['vote_id', 'group_code'], how='left'); es.loc[es.group_code == 'NI', 'gm'] = ''
    es['gm'] = es.gm.fillna('')
    vv = v.set_index('id'); es['ts'] = es.vote_id.map(vv.timestamp.astype(str))

    # --- altas, bajas y cambios de grupo
    HTG = {'EPP': 'PPE', 'SD': 'S&D', 'RENEW': 'Renew', 'GREEN_EFA': 'Verdes/ALE', 'GUE_NGL': 'Izquierda', 'ECR': 'ECR', 'NI': 'NI', 'PFE': 'Patriotas', 'ESN': 'ESN', 'ID': 'ID'}
    PART = {'PP': 'PP', 'PSOE': 'PSOE', 'PSC-PSOE': 'PSOE (PSC)', 'VOX': 'Vox', 'PODEMOS': 'Podemos', 'BNG': 'BNG', 'EH BILDU': 'EH Bildu', 'ERC': 'ERC',
            'JUNTS-UE': 'Junts', 'JUNTS': 'Junts', 'PNV': 'PNV', 'SMR': 'Sumar', 'Catalunya en Comú': 'Comuns', 'Compromís': 'Compromís', 'SALF': 'SALF', 'Independiente': 'independiente'}
    dmy = lambda s: '/'.join(str(int(x)) for x in reversed(str(s)[:10].split('-')))
    ult = es.sort_values('ts').groupby('member_id').last()
    for i, r in ult.iterrows():
        i = int(i)
        if i not in MM or t not in MM[i][3]:
            mm = mem.set_index('id').loc[i]; ap_ = ' '.join(w.capitalize() if w.isupper() else w for w in str(mm.last_name).split())
            pa = PART.get(str(r.national_party_short_label), str(r.national_party_short_label)); gr = HTG.get(r.group_code, 'NI')
            ini = es[es.member_id == i].ts.min()
            fila = [pa, gr, 's', dmy(ini), pa, '', []]
            if i in MM: MM[i][3][t] = fila
            else:
                m = [i, ap_, str(mm.first_name).strip(), {t: fila}, {}]; M.append(m); MM[i] = m
            aviso(f'Alta provisional: {mm.first_name} {ap_} ({pa}, {gr}), desde el {dmy(ini)}. Revisa nombre completo, partido, candidatura y a quién sustituye.')
    hoy = gmem[(gmem.term == T)]
    for i in [m[0] for m in M if t in m[3]]:
        x = MM[i][3][t]; h = hoy[hoy.member_id == i]
        if not len(h): continue
        abiertos = h[h.end_date.isna()]
        if not len(abiertos) and not x[5]:
            fin = str(h.end_date.max())[:10]
            x[5] = dmy(fin); aviso(f'Baja provisional: {MM[i][2]} {MM[i][1]} dejó el escaño el {dmy(fin)}. Añade quién le sustituye (manual, «Cuando cambia un eurodiputado»).')
        elif len(abiertos):
            gr = HTG.get(str(abiertos.sort_values('start_date').iloc[-1].group_code), 'NI')
            act = x[6][-1][0] if x[6] else x[1]
            if gr != act:
                desde = dmy(abiertos.sort_values('start_date').iloc[-1].start_date)
                x[6].append([gr, desde]); aviso(f'Cambio de grupo provisional: {MM[i][2]} {MM[i][1]} pasa de {act} a {gr} el {desde}.')

    # --- orden de eurodiputados en las cadenas de voto: el de siempre más las altas al final
    vx = list(VX[t]); nuevos = sorted(set(int(x) for x in es.member_id.unique()) - set(vx)); vx += nuevos; VX[t] = vx
    pos = {}
    K = {'FOR': 'f', 'AGAINST': 'c', 'ABSTENTION': 'a', 'DID_NOT_VOTE': 'n'}
    piv = es.pivot_table(index='vote_id', columns='member_id', values='position', aggfunc='first')
    col = {int(c): k for k, c in enumerate(piv.columns)}
    for vid, row in zip(piv.index, piv.values):
        pos[int(vid)] = ''.join(K.get(row[col[i]], '.') if i in col and isinstance(row[col[i]], str) else '.' for i in vx)

    # --- votaciones finales (votos.json)
    mains = v[v.is_main.astype(bool)].sort_values('timestamp', ascending=False)
    falta = mains[~mains.id.astype(str).isin(TIT)]
    try:
        nuevo = titulos_es(falta, a.sin_api)
    except Exception as e:
        nuevo = {}; print('aviso: no se pudieron pedir los títulos en español:', str(e)[:200])
    TIT.update(nuevo)
    if len(falta) - len(nuevo): print('votaciones finales sin título en español todavía:', len(falta) - len(nuevo))
    filas = []
    for h in mains.itertuples():
        en = lim(h.display_title); esT = TIT.get(str(h.id))
        r = [int(h.id), T, str(h.timestamp)[:10], esT or en, '' if nan(h.reference) else h.reference, int(h.count_for), int(h.count_against), int(h.count_abstention),
             h.result if isinstance(h.result, str) else '', pos.get(int(h.id), '.' * len(vx))]
        if esT: r += [en, 1]
        filas.append(r)
    VO = [VX] + filas + [r for r in VO[1:] if r[1] != T]

    # --- todas las votaciones (enmiendas y partes) y referencias
    es_ref = {}; es_proc = {}
    # títulos en español de la legislatura anterior, para procedimientos que vienen de ella
    t9 = lee(os.path.join(B, 'titulos-es-9.json'))
    for h in mains.itertuples():
        e = TIT.get(str(h.id))
        if e:
            if not nan(h.reference): es_ref.setdefault(h.reference, e)
            if not nan(h.procedure_reference): es_proc.setdefault(h.procedure_reference, e)
    for k, e in t9['referencias'].items(): es_ref.setdefault(k, e)
    for k, e in t9['procedimientos'].items(): es_proc.setdefault(k, e)
    TL = []; TI = {}; rows = []
    def ti(es_, en):
        k = (es_, en)
        if k not in TI: TI[k] = len(TL); TL.append([es_, en] if es_ != en else [es_])
        return TI[k]
    vids = set(int(x) for x in v.id)
    REF = {k: x for k, x in REF.items() if not (k.isdigit() and int(k) in vids)}
    for h in v.sort_values('timestamp', ascending=False).itertuples():
        if int(h.id) not in pos: continue
        en = lim(h.display_title); esT = TIT.get(str(h.id)) or es_ref.get(h.reference) or es_proc.get(h.procedure_reference) or en
        am, d = descripcion(h)
        refs = ['' if nan(h.reference) else h.reference, '' if nan(h.texts_adopted_reference) else h.texts_adopted_reference,
                '' if nan(h.procedure_reference) else h.procedure_reference, '' if nan(h.procedure_type) else h.procedure_type, '']
        if bool(h.is_main): REF[str(h.id)] = [d] + refs; continue
        rows.append([int(h.id), str(h.timestamp)[:10], ti(esT, en), 'E' if am else 'P', d, int(h.count_for), int(h.count_against), int(h.count_abstention),
                     {'ADOPTED': 'A', 'REJECTED': 'R'}.get(h.result, ''), pos[int(h.id)]] + refs)
    VT10 = {'t': TL, 'v': rows}

    # --- totales por eurodiputado
    ac = es[(es.position != 'DID_NOT_VOTE') & (es.group_code != 'NI') & (es.gm != '')]
    for i, x in es.groupby('member_id'):
        c = x.position.value_counts(); y = ac[ac.member_id == i]
        if int(i) in MM: MM[int(i)][4][t] = [len(x), int(c.get('FOR', 0)), int(c.get('AGAINST', 0)), int(c.get('ABSTENTION', 0)),
                                           round(100 * float((y.position == y.gm).mean()), 1) if len(y) else None]

    # --- coincidencias, votos contra el grupo y mapa de partidos
    Kn = {'FOR': 1, 'AGAINST': 2, 'ABSTENTION': 3}
    es['z'] = es.position.map(Kn).fillna(0).astype(int); es['w'] = es.gm.map(Kn).fillna(0).astype(int)
    ks = v.sort_values('timestamp').id.tolist(); ks = [k for k in ks if k in pos]
    Z = es.pivot_table(index='member_id', columns='vote_id', values='z', aggfunc='first').reindex(columns=ks).fillna(0).astype(int)
    Wm = es.pivot_table(index='member_id', columns='vote_id', values='w', aggfunc='first').reindex(columns=ks).fillna(0).astype(int)
    keys = [str(k) for k in ks]; ids = [int(i) for i in Z.index]; mset = set(str(x) for x in mains.id)
    AF[t], rb = afinidad(ids, Z.values, Wm.values, keys, mset)
    for i in list(RB):
        RB[i].pop(t, None)
        if not RB[i]: RB.pop(i)
    for i, x in rb.items(): RB.setdefault(i, {})[t] = x
    PT[t] = partidos(ids, Z.values, Wm.values, keys, MM, mset)

    # --- cargos
    try:
        actuales = [m[0] for m in M if t in m[3] and not m[3][t][5]]
        if cargos_api(actuales, orgl, C, a.sin_api): print('cargos actualizados', flush=True)
    except Exception as e:
        aviso(f'No se pudieron actualizar los cargos y comisiones ({e}); se mantienen los anteriores.')

    # --- comprobaciones antes de escribir
    errores = []
    n10 = [m for m in M if t in m[3]]
    if not 55 <= sum(1 for m in n10 if not m[3][t][5]) <= 75: errores.append('número de eurodiputados actuales fuera de lo normal')
    if len(filas) < antes['principales']: errores.append(f'hay menos votaciones finales que antes ({len(filas)} frente a {antes["principales"]})')
    for r in filas:
        if len(r[9]) != len(vx): errores.append('cadena de votos con longitud incorrecta'); break
    if errores:
        print('ERROR: no se cambia nada.\n- ' + '\n- '.join(errores)); sys.exit(1)

    resumen = {'principales_10': len(filas), 'todas_10': len(pos), 'eurodiputados': len(M), 'fecha': max(r[2] for r in filas) if filas else '',
               'howtheyvote': fecha_htv}
    print(json.dumps(resumen), flush=True)
    if a.prueba:
        print('Prueba: no se escribe nada.'); return

    # --- escribir
    def gj(p, x, lineas=False):
        with open(p, 'w', encoding='utf-8') as h:
            if lineas: h.write('[\n' + ',\n'.join(json.dumps(y, ensure_ascii=False, separators=(',', ':')) for y in x) + '\n]')
            else: json.dump(x, h, ensure_ascii=False, separators=(',', ':'))
    gj(os.path.join(D, 'votos.json'), VO, True)
    s = json.dumps(VT10, ensure_ascii=False, separators=(',', ':')).replace('],[', '],\n[')
    open(os.path.join(D, f'votaciones-{T}.json'), 'w', encoding='utf-8').write(s)
    gj(os.path.join(D, 'referencias.json'), REF); gj(os.path.join(D, 'afinidad.json'), AF); gj(os.path.join(D, 'rebeldes.json'), RB)
    gj(os.path.join(D, 'partidos.json'), PT); gj(os.path.join(D, 'cargos.json'), [orgl, C]); gj(os.path.join(B, 'titulos-es.json'), TIT)
    M.sort(key=lambda m: str(m[0]))
    open(os.path.join(R, 'js', 'eurodiputados.js'), 'w', encoding='utf-8').write('const M=' + json.dumps(M, ensure_ascii=False, separators=(',', ':')) + ';\n')
    import descargas, cifras, parlamento
    FI = descargas.rehacer(R, M, VO, es, v, AF, PT, orgl, C, aviso)
    resumen['cifras'] = cifras.rehacer(R, M, VO, FI)
    parlamento.rehacer(R, v, mv, mem, {r[0]: r for r in filas})
    if AVISOS:
        with open(os.path.join(R, 'aviso.md'), 'a', encoding='utf-8') as h:
            h.write('## Cambios añadidos de forma provisional\n\n' + '\n'.join('- ' + x for x in AVISOS) + '\n\n')
    print('Hecho.', flush=True)

if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main()
