"""Escribe en js/app.js la lista de eurodiputados que tienen foto en la carpeta fotos/.

Cada foto se guarda como fotos/<código del Parlamento>.jpg (por ejemplo fotos/197702.jpg).
El crédito que se muestra al pasar el ratón por la foto va en fotos/credito.txt (una línea).
"""
import json, os, re

PAT = re.compile(r"""FOTOS=\[[^\]]*\],FOTOCRED=(?:'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")""")


def rehacer(R):
    d = os.path.join(R, 'fotos'); ids = []
    if os.path.isdir(d):
        ids = sorted(int(f[:-4]) for f in os.listdir(d) if re.fullmatch(r'\d+\.jpg', f))
    cred = ''
    c = os.path.join(d, 'credito.txt')
    if os.path.exists(c):
        lineas = [x.strip() for x in open(c, encoding='utf-8-sig').read().splitlines() if x.strip()]
        cred = lineas[0] if lineas else ''
    p = os.path.join(R, 'js', 'app.js'); s = open(p, encoding='utf-8').read()
    nuevo = 'FOTOS=' + json.dumps(ids, separators=(',', ':')) + ',FOTOCRED=' + json.dumps(cred, ensure_ascii=False)
    if not PAT.search(s): raise RuntimeError('no se encontró la lista de fotos en js/app.js')
    open(p, 'w', encoding='utf-8').write(PAT.sub(lambda m: nuevo, s, count=1))
    return len(ids)


if __name__ == '__main__':
    R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    print('Fotos encontradas:', rehacer(R))
