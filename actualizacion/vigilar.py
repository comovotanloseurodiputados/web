"""Comprueba cada semana si ha cambiado algo que obligue a actualizar «Cómo votan los eurodiputados españoles».

- Altas y bajas de eurodiputados españoles y cambios de grupo (API de datos abiertos del Parlamento Europeo).
- Nuevas votaciones publicadas por HowTheyVote.eu.

Si hay cambios, escribe un aviso en aviso.md (el flujo de GitHub lo convierte en una incidencia, que GitHub
manda por correo) y actualiza estado.json. Si no hay cambios, no hace nada.
Uso: python3 vigilar.py            (comprueba y guarda)
     python3 vigilar.py --prueba   (comprueba sin guardar)
"""
import json, os, sys, urllib.request, datetime
AQUI = os.path.dirname(os.path.abspath(__file__)); RAIZ = os.path.dirname(AQUI)

API = "https://data.europarl.europa.eu/api/v2/meps/show-current?country-of-representation=ES&format=application%2Fld%2Bjson&offset=0&limit=200"
HTV = "https://github.com/HowTheyVote/data/releases/latest/download/last_updated.txt"
FICHA = "https://www.europarl.europa.eu/meps/es/{}"

def baja(url):
    req = urllib.request.Request(url, headers={"User-Agent": "comovotan-vigilar/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8")

def main():
    prueba = "--prueba" in sys.argv
    try:
        antes = json.load(open(os.path.join(AQUI, "estado.json"), encoding="utf-8"))
    except FileNotFoundError:
        antes = {}
    datos = json.loads(baja(API))["data"]
    ahora = {d["identifier"]: {"nombre": f'{d.get("givenName","")} {d.get("familyName","")}'.strip() or d["label"],
                               "grupo": d.get("api:political-group", "")} for d in datos}
    htv = baja(HTV).strip()
    avisos = []
    previos = antes.get("eurodiputados", {})
    if previos:
        for i in sorted(set(ahora) - set(previos)):
            avisos.append(f"- **Alta:** {ahora[i]['nombre']} ({ahora[i]['grupo']}). Ficha: {FICHA.format(i)}")
        for i in sorted(set(previos) - set(ahora)):
            avisos.append(f"- **Baja:** {previos[i]['nombre']} ya no figura entre los eurodiputados españoles. Ficha: {FICHA.format(i)}")
        for i in sorted(set(ahora) & set(previos)):
            if ahora[i]["grupo"] != previos[i]["grupo"]:
                avisos.append(f"- **Cambio de grupo:** {ahora[i]['nombre']}, de {previos[i]['grupo']} a {ahora[i]['grupo']}.")
    if len(ahora) != antes.get("escanos", len(ahora)):
        avisos.append(f"- El número de eurodiputados españoles ha pasado de {antes.get('escanos')} a {len(ahora)}.")
    votos_nuevos = antes.get("howtheyvote") and htv != antes["howtheyvote"]
    texto = ""
    if avisos:
        texto += "## Cambios en los eurodiputados españoles\n\n" + "\n".join(avisos) + "\n\n" \
                 "Qué hacer: sigue el apartado «Cuando cambia un eurodiputado» del manual. " \
                 "Revisa nombre completo, partido y candidatura antes de publicar.\n\n"
    if votos_nuevos:  # se actualizan solas (actualizar.py): solo se informa en el registro
        print(f"HowTheyVote publicó datos nuevos ({htv[:10]}).")
    print(texto or "Sin cambios.")
    if texto:
        open(os.path.join(RAIZ, "aviso.md"), "w", encoding="utf-8").write(texto)
    if not prueba:
        json.dump({"comprobado": datetime.date.today().isoformat(), "escanos": len(ahora), "howtheyvote": htv,
                   "eurodiputados": ahora}, open(os.path.join(AQUI, "estado.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
