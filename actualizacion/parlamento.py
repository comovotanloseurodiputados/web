"""Versión con todos los países (carpeta parlamento/): rehace la 10.ª legislatura."""
import json, os, pycountry
# grupos: clave -> (nombre ES, nombre EN, color)
G={'COM':('Comunistas','Communists','izq'),'GUE':('Izquierda Unitaria Europea','European United Left','izq'),'CG':('Coalición de Izquierdas','Left Unity','izq'),'GUE/NGL':('Izquierda Unitaria (GUE/NGL)','GUE/NGL','izq'),'Izquierda':('La Izquierda','The Left','izq'),
 'Verdes':('Los Verdes','Greens','ver'),'Verdes/ALE':('Verdes/ALE','Greens/EFA','ver'),'ARC':('Arco Iris','Rainbow Group','arc'),'CDI':('Coordinación Técnica (CDI)','Technical Coordination (CDI)','ni'),'ARE':('Alianza Radical Europea','European Radical Alliance','are'),
 'SOC':('Socialistas','Socialists','soc'),'PSE':('Socialistas (PSE)','Socialists (PES)','soc'),'S&D':('Socialistas y Demócratas','Socialists and Democrats','soc'),
 'LIB':('Liberales y Demócratas','Liberals and Democrats','lib'),'LDR':('Liberales (LDR)','Liberals (LDR)','lib'),'ELDR':('Liberales (ELDR)','Liberals (ELDR)','lib'),'ALDE':('Liberales (ALDE)','Liberals (ALDE)','lib'),'Renew':('Renew Europe','Renew Europe','lib'),
 'PPE':('Partido Popular Europeo','European People’s Party','ppe'),'PPE-DE':('PPE-DE','EPP-ED','ppe'),'FE':('Forza Europa','Forza Europa','fe'),
 'ED':('Demócratas Europeos','European Democrats','con'),'ECR':('Conservadores (ECR)','Conservatives (ECR)','con'),
 'DEP':('Demócratas Europeos Progresistas','European Progressive Democrats','rde'),'RDE':('Alianza Democrática Europea','European Democratic Alliance','rde'),'UPE':('Unión por Europa','Union for Europe','rde'),'UEN':('Europa de las Naciones (UEN)','Union for Europe of the Nations','rde'),
 'EDN':('Europa de las Naciones','Europe of Nations','efd'),'EDD':('Democracias y Diferencias','Europe of Democracies and Diversities','efd'),'IND/DEM':('Independencia/Democracia','Independence/Democracy','efd'),'EFD':('Libertad y Democracia (EFD)','Europe of Freedom and Democracy','efd'),'EFDD':('EFDD','EFDD','efd'),
 'DR':('Derecha Europea','European Right','pat'),'ENF':('Europa de las Naciones y la Libertad','Europe of Nations and Freedom','pat'),'ID':('Identidad y Democracia','Identity and Democracy','pat'),'Patriotas':('Patriotas por Europa','Patriots for Europe','pat'),'ESN':('Europa de las Naciones Soberanas','Europe of Sovereign Nations','esn'),
 'NI':('No inscritos','Non-attached','ni')}
ORD=['COM','GUE','CG','GUE/NGL','Izquierda','Verdes','Verdes/ALE','ARC','CDI','ARE','SOC','PSE','S&D','LIB','LDR','ELDR','ALDE','Renew','PPE','PPE-DE','FE','ED','ECR','DEP','RDE','UPE','UEN','EDN','EDD','IND/DEM','EFD','EFDD','DR','ENF','ID','Patriotas','ESN','NI']
HIX={1:{'S':'SOC','E':'PPE','C':'ED','M':'COM','L':'LIB','G':'DEP','R':'CDI','N':'NI','0':'NI'},2:{'S':'SOC','E':'PPE','C':'ED','M':'COM','L':'LDR','G':'RDE','R':'ARC','X':'DR','N':'NI','V':'Verdes','O':'CG'},
 3:{'S':'SOC','E':'PPE','C':'ED','M':'GUE','O':'CG','L':'LDR','G':'RDE','R':'ARC','V':'Verdes','X':'DR','N':'NI'},4:{'S':'PSE','E':'PPE','L':'ELDR','M':'GUE/NGL','V':'Verdes','R':'ARE','G':'UPE','F':'FE','A':'EDN','N':'NI'},5:{'S':'PSE','E':'PPE-DE','L':'ELDR','M':'GUE/NGL','V':'Verdes/ALE','G':'UEN','A':'EDD','N':'NI'}}
HTG={'EPP':'PPE','SD':'S&D','RENEW':'Renew','GREEN_EFA':'Verdes/ALE','GUE_NGL':'GUE/NGL','ECR':'ECR','NI':'NI','PFE':'Patriotas','ID':'ID','ESN':'ESN','GUE_NGL_1995_0':'GUE/NGL'}
PART={'i','y','de','del','della','van','von','der','den','da','di','dos','das','la','le','les','des','du','zu','ten','ter','e'}
def tc(w):
  return w if w.lower() in PART and w.islower() else ('-'.join(x[:1].upper()+x[1:].lower() for x in w.split('-')) if w.isupper() else w)
def tcs(s):
  p=str(s).split();return ' '.join(w.lower() if (k>0 and w.lower() in PART) else tc(w) for k,w in enumerate(p))

def rehacer(R, v, mv, mem, MAIN):
    """MAIN: {id: fila de votos.json} de la 10.ª legislatura."""
    O = os.path.join(R, 'parlamento', 'datos')
    if not os.path.isdir(O): return
    ids = [int(k) for k in MAIN]; idx = {k: j for j, k in enumerate(ids)}
    m = mv[mv.vote_id.isin(ids)]; mem = mem.set_index('id')
    K = {'FOR': 'f', 'AGAINST': 'c', 'ABSTENTION': 'a', 'DID_NOT_VOTE': 'n'}; ents = {}
    for row in m.itertuples():
        key = (row.member_id, HTG.get(str(row.group_code), 'NI')); e = ents.get(key)
        if e is None:
            x = mem.loc[row.member_id]; c = pycountry.countries.get(alpha_3=str(row.country_code))
            e = ents[key] = [f"{str(x.first_name).strip()} {tcs(str(x.last_name).strip())}", c.alpha_2 if c else '??', key[1], ['.'] * len(ids)]
        e[3][idx[row.vote_id]] = K.get(str(row.position), 'n')
    vv = v.set_index('id'); votes = []
    for k in ids:
        r = MAIN[k]; es = r[3]; en = r[10] if len(r) > 10 and isinstance(r[10], str) else es; h = vv.loc[k]
        votes.append([k, str(h.timestamp)[:10], es, en if en != es else '', int(h.count_for), int(h.count_against), int(h.count_abstention), r[8]])
    ents = [e for e in ents.values() if any(ch in 'fcan' for ch in e[3])]
    for e in ents: e[3] = ''.join(e[3])
    gs = sorted({e[2] for e in ents}, key=ORD.index); ents.sort(key=lambda e: (ORD.index(e[2]), e[1], e[0]))
    P = [[e[0], e[1], gs.index(e[2])] for e in ents]
    V = [vt + [''.join(e[3][j] for e in ents)] for j, vt in enumerate(votes)]
    V.sort(key=lambda x: (x[1], str(x[0])), reverse=True)
    ok = sum(1 for x in V if abs(x[-1].count('f') - x[4]) <= 15 and abs(x[-1].count('c') - x[5]) <= 15)
    if ok < len(V) * 0.98: raise RuntimeError(f'parlamento/: el recuento no cuadra en {len(V) - ok} votaciones')
    s = json.dumps({'t': 10, 'g': [[g, *G[g]] for g in gs], 'p': P, 'v': V, 'fuente': 'howtheyvote', 'titulos': True}, ensure_ascii=False, separators=(',', ':')).replace('],[', '],\n[')
    open(os.path.join(O, 't10.json'), 'w', encoding='utf-8').write(s)
    # enlaces de la versión de todos los países
    rp = os.path.join(R, 'datos', 'referencias.json')
    if os.path.exists(rp): open(os.path.join(O, 'referencias.json'), 'w', encoding='utf-8').write(open(rp, encoding='utf-8').read())
