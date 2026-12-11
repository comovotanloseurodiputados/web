"""Escribe en la web las cifras que cambian: personas, votaciones, fecha de los datos y lista de descargas."""
import datetime, json, os, re

MES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
MON = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
es_n = lambda n: f'{n:,}'.replace(',', '.') if n >= 1000 else str(n)
en_n = lambda n: f'{n:,}'


def rehacer(R, M, VO, FI, hoy=None):
    hoy = hoy or datetime.date.today()
    t10 = [r for r in VO[1:] if r[1] == 10]
    con = sum(1 for r in t10 if len(r) > 11 and r[11] == 1)
    ult = max(r[2] for r in t10); y, m, d = map(int, ult.split('-'))
    nom = sum(x[0] for k, x in FI.items() if k.startswith('votos-nominales-'))
    pri = FI['votaciones-principales.csv'][0]; pers = len(M)
    V = {'PERS': str(pers), 'NOM_ES': es_n(nom), 'NOM_EN': en_n(nom), 'PRI_ES': es_n(pri), 'PRI_EN': en_n(pri), 'ANIO': str(max(y, 2026)),
         'T10_ES': es_n(len(t10)), 'T10_EN': en_n(len(t10)), 'T10ES_ES': es_n(con), 'T10ES_EN': en_n(con), 'T10PCT': str(round(100 * con / len(t10))) if t10 else '0',
         'FECHA_ES': f'{d} de {MES[m - 1]} de {y}', 'FECHA_EN': f'{d} {MON[m - 1]} {y}',
         'MES_ES': f'{MES[hoy.month - 1]} de {hoy.year}', 'MES_EN': f'{MON[hoy.month - 1]} {hoy.year}'}
    s = open(os.path.join(R, 'actualizacion', 'base', 'plantilla.html'), encoding='utf-8').read()
    s = re.sub(r'\{\{(\w+)\}\}', lambda x: V[x[1]], s)
    if '{{' in s: raise RuntimeError('quedan marcas sin rellenar en la plantilla')
    open(os.path.join(R, 'index.html'), 'w', encoding='utf-8').write(s)

    p = os.path.join(R, 'js', 'app.js'); js = open(p, encoding='utf-8').read()
    a = js.index('const FICH=['); b = js.index('];', a) + 2
    F = json.loads(js[a + len('const FICH='):b - 1])
    for f in F:
        if f[0] in FI: f[1], f[2] = FI[f[0]]
        if f[0] == 'eurodiputados.csv':
            f[3] = f'Las {pers} personas, con su código oficial y sus legislaturas.'; f[4] = f'All {pers} people, with official ID and terms.'
        if f[0] == 'votos-nominales-10.csv':
            f[3] = re.sub(r'de 2024 a \d{4}', f'de 2024 a {V["ANIO"]}', f[3]); f[4] = re.sub(r'from 2024 to \d{4}', f'from 2024 to {V["ANIO"]}', f[4])
    js = js[:a] + 'const FICH=' + json.dumps(F, ensure_ascii=False) + ';' + js[b:]
    open(p, 'w', encoding='utf-8').write(js)
    return V
