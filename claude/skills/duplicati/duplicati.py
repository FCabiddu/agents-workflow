#!/usr/bin/env python3
"""Trova frasi quasi uguali nei file del sistema di lavoro.

Non modifica nessun file: stampa un rapporto Markdown su stdout.
Uso: python3 -I duplicati.py [--extra FILE ...] [--soglia 0.8]
     [--soglia-bassa 0.5] [--eccezioni FILE]
Uscita: 0 ok (anche con file o cartelle di default mancanti, riportati nel
Riepilogo), 2 errore d'uso (compreso un --extra che non esiste).
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from collections import Counter, defaultdict

HOME = os.path.expanduser("~")
RADICI = [
    os.path.join(HOME, "agents-workflow", "claude"),
    os.path.join(HOME, "agents-workflow", "standards"),
    os.path.join(HOME, "agents-workflow", "template"),
]
FILE_PERSONALE = os.path.join(HOME, "projects", "_personale", "CLAUDE.md")
CARTELLE_SALTATE = {".git", ".trash"}
MIN_PAROLE = 8
QUOTA_RUMORE = 0.4  # quota di token tecnici oltre la quale la frase è scartata
MAX_CARATTERI = 200
# Metadati di testata («chiave: valore» subito dopo il titolo o il frontmatter):
# il valore è «breve», e quindi scartato, se ha al più MAX_PAROLE_METADATO parole,
# oppure se è una sola frase (nessun punto seguito da spazio) di al più
# MAX_PAROLE_METADATO_FRASE parole, come l'elenco dei progetti di una scheda.
MAX_PAROLE_METADATO = 12
MAX_PAROLE_METADATO_FRASE = 30

RE_URL = re.compile(r"(?:https?|ftp)://\S+|www\.\S+", re.IGNORECASE)
RE_PREFISSO = re.compile(r"^\s*(?:>\s*|[-*+]\s+|\d+[.)]\s+|#{1,6}\s+|\[[ xX]\]\s+)")
RE_SEPARATORE = re.compile(r"^:?-{2,}:?$")
RE_DIVISIONE = re.compile(r"[.;:](?=\s)")
RE_PAROLA = re.compile(r"\w+", re.UNICODE)
RE_METADATO = re.compile(r"^([a-zà-ü_]+):(?:\s+(.*))?$")
RE_TITOLO_1 = re.compile(r"^#\s")
RE_RECINTO = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
RE_FINE_FRASE = re.compile(r"\.\s")
RE_VERSIONE = re.compile(r"^@?[\w.\-]+(?:/[\w.\-]+)?@[\w.\-^~*]+$")


class ErroreUso(Exception):
    pass


def abbrevia(percorso: str) -> str:
    if percorso == HOME:
        return "~"
    if percorso.startswith(HOME + os.sep):
        return "~" + percorso[len(HOME):]
    return percorso


def raccogli_file(extra: list[str]) -> tuple[list[str], list[str]]:
    """Restituisce (file da leggere, percorsi di default non trovati).

    Un percorso di default mancante non è un errore. Un --extra mancante sì.
    """
    trovati: dict[str, str] = {}
    mancanti: list[str] = []
    for radice in RADICI:
        if not os.path.isdir(radice):
            mancanti.append(radice)
            continue
        for cartella, sottocartelle, nomi in os.walk(radice):
            sottocartelle[:] = sorted(d for d in sottocartelle if d not in CARTELLE_SALTATE)
            for nome in sorted(nomi):
                if nome.endswith(".md"):
                    percorso = os.path.join(cartella, nome)
                    trovati.setdefault(os.path.realpath(percorso), percorso)
    if os.path.isfile(FILE_PERSONALE):
        trovati.setdefault(os.path.realpath(FILE_PERSONALE), FILE_PERSONALE)
    else:
        mancanti.append(FILE_PERSONALE)
    for percorso in extra:
        percorso = os.path.abspath(os.path.expanduser(percorso))
        if not os.path.isfile(percorso):
            raise ErroreUso("file non trovato: " + percorso)
        trovati.setdefault(os.path.realpath(percorso), percorso)
    return sorted(trovati.values()), mancanti


def leggi_eccezioni(percorso: str) -> list[re.Pattern]:
    if not os.path.isfile(percorso):
        raise ErroreUso("file delle eccezioni non trovato: " + percorso)
    regole = []
    with open(percorso, encoding="utf-8") as f:
        for n, riga in enumerate(f, 1):
            riga = riga.rstrip("\n")
            if not riga.strip() or riga.lstrip().startswith("#"):
                continue
            try:
                regole.append(re.compile(riga, re.IGNORECASE))
            except re.error as e:
                raise ErroreUso("espressione non valida in %s riga %d: %s" % (percorso, n, e))
    return regole


def e_metadato_breve(valore: str) -> bool:
    parole = len(valore.split())
    if parole <= MAX_PAROLE_METADATO:
        return True
    return parole <= MAX_PAROLE_METADATO_FRASE and not RE_FINE_FRASE.search(valore + " ")


def righe_utili(testo: str):
    """Produce (numero_riga, testo) saltando frontmatter, blocchi di codice e metadati di testata."""
    righe = testo.split("\n")
    i = 0
    # Fase dei metadati: "attesa" (prima del titolo), "cerca" (dopo titolo o
    # frontmatter, il blocco non è ancora iniziato), "dentro" (nel blocco), "fine".
    fase = "attesa"
    if righe and righe[0].strip() == "---":
        for k in range(1, len(righe)):
            if righe[k].strip() == "---":
                i = k + 1
                fase = "cerca"
                break
    recinto = None  # (carattere, lunghezza) del recinto di codice aperto
    for n in range(i, len(righe)):
        riga = righe[n]
        m = RE_RECINTO.match(riga)
        if recinto is not None:
            # chiude solo un recinto dello stesso carattere, lungo almeno quanto quello di apertura
            if m and m.group(1)[0] == recinto[0] and len(m.group(1)) >= recinto[1] and not m.group(2).strip():
                recinto = None
            continue
        if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
            recinto = (m.group(1)[0], len(m.group(1)))
            if fase in ("cerca", "dentro"):
                fase = "fine"
            continue
        if fase == "attesa":
            if RE_TITOLO_1.match(riga):
                fase = "cerca"
        elif fase in ("cerca", "dentro"):
            md = RE_METADATO.match(riga)
            if md and e_metadato_breve(md.group(2) or ""):
                fase = "dentro"
                continue  # riga di metadati come «tipo: componente»
            if fase == "cerca" and RE_TITOLO_1.match(riga):
                pass  # titolo dopo il frontmatter: il blocco può seguire
            elif fase == "dentro" or riga.strip():
                fase = "fine"  # il blocco finisce alla prima riga che non è un metadato
        yield n + 1, riga


def celle(riga: str) -> list[str]:
    """Una riga normale è una sola cella; una riga di tabella si divide su |."""
    if riga.lstrip().startswith("|"):
        return [c for c in riga.strip().strip("|").split("|") if not RE_SEPARATORE.match(c.strip())]
    return [riga]


def pulisci_prefissi(testo: str) -> str:
    while True:
        nuovo = RE_PREFISSO.sub("", testo, count=1)
        if nuovo == testo:
            return testo.strip()
        testo = nuovo


def frasi_di_riga(riga: str) -> list[str]:
    risultato = []
    for cella in celle(riga):
        cella = pulisci_prefissi(cella)
        cella = RE_URL.sub(" ", cella)
        cella += " "
        inizio = 0
        pezzi = []
        for m in RE_DIVISIONE.finditer(cella):
            if cella.count("`", 0, m.start()) % 2 == 0:  # non dividere dentro il codice in linea
                pezzi.append(cella[inizio:m.start()])
                inizio = m.end()
        pezzi.append(cella[inizio:])
        for pezzo in pezzi:
            pezzo = re.sub(r"\s+", " ", pezzo).strip(" \t")
            if pezzo:
                risultato.append(pezzo)
    return risultato


def e_token_tecnico(token: str) -> bool:
    token = token.strip("`*_()[]<>,.;:\"'")
    if not token:
        return False
    return bool(RE_VERSIONE.match(token)) or "/" in token


def e_rumore(frase: str) -> bool:
    token = [t for t in frase.split() if RE_PAROLA.search(t)]
    if not token:
        return True
    tecnici = sum(1 for t in token if e_token_tecnico(t))
    return tecnici / len(token) >= QUOTA_RUMORE


def accorcia(testo: str) -> str:
    return testo if len(testo) <= MAX_CARATTERI else testo[: MAX_CARATTERI - 1].rstrip() + "…"


class UnioneRicerca:
    def __init__(self, n: int):
        self.p = list(range(n))

    def trova(self, x: int) -> int:
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def unisci(self, a: int, b: int) -> None:
        a, b = self.trova(a), self.trova(b)
        if a != b:
            self.p[max(a, b)] = min(a, b)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Trova frasi quasi uguali nei file del sistema.")
    ap.add_argument("--extra", action="append", default=[], metavar="FILE",
                    help="file in più da leggere (ripetibile)")
    ap.add_argument("--soglia", type=float, default=0.8,
                    help="somiglianza minima dei gruppi «quasi uguali» (default 0.8)")
    ap.add_argument("--soglia-bassa", type=float, default=0.5, dest="soglia_bassa",
                    help="somiglianza minima delle coppie «simili» (default 0.5)")
    ap.add_argument("--eccezioni", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "eccezioni.txt"),
                    help="file con le frasi ripetute apposta (default: eccezioni.txt accanto allo script)")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 0 if e.code == 0 else 2

    try:
        if not (0 < args.soglia_bassa <= args.soglia <= 1):
            raise ErroreUso("servono 0 < --soglia-bassa <= --soglia <= 1")
        eccezioni = leggi_eccezioni(os.path.abspath(os.path.expanduser(args.eccezioni)))
        file_letti, non_trovati = raccogli_file(args.extra)
    except ErroreUso as e:
        print("Errore: %s" % e, file=sys.stderr)
        return 2

    caratteri = 0
    frasi: list[tuple[str, int, str]] = []  # (file, riga, testo)
    escluse_eccezioni = 0
    scartate = 0
    for percorso in file_letti:
        try:
            with open(percorso, encoding="utf-8") as f:
                testo = f.read()
        except (OSError, UnicodeDecodeError) as e:
            print("Errore: impossibile leggere %s: %s" % (percorso, e), file=sys.stderr)
            return 2
        caratteri += len(testo)
        for n, riga in righe_utili(testo):
            for frase in frasi_di_riga(riga):
                parole = [t for t in frase.split() if RE_PAROLA.search(t)]
                if len(parole) < MIN_PAROLE or e_rumore(frase):
                    scartate += 1
                    continue
                if any(r.search(frase) for r in eccezioni):
                    escluse_eccezioni += 1
                    continue
                frasi.append((percorso, n, frase))

    # Shingle di 3 parole minuscole.
    shingle: list[frozenset] = []
    for _, _, frase in frasi:
        parole = RE_PAROLA.findall(frase.lower())
        shingle.append(frozenset(tuple(parole[i:i + 3]) for i in range(len(parole) - 2)))

    indice: dict[tuple, list[int]] = defaultdict(list)
    for i, s in enumerate(shingle):
        for sh in s:
            indice[sh].append(i)

    coppie: list[tuple[float, int, int]] = []
    for i, s in enumerate(shingle):
        if not s:
            continue
        comuni: Counter = Counter()
        for sh in s:
            for j in indice[sh]:
                if j > i:
                    comuni[j] += 1
        for j, c in comuni.items():
            if frasi[i][0] == frasi[j][0] and frasi[i][1] == frasi[j][1]:
                continue  # stessa riga dello stesso file
            j_ = c / (len(s) + len(shingle[j]) - c)
            if j_ >= args.soglia_bassa:
                coppie.append((j_, i, j))

    ur = UnioneRicerca(len(frasi))
    for pt, i, j in coppie:
        if pt >= args.soglia:
            ur.unisci(i, j)
    gruppi_map: dict[int, list[int]] = defaultdict(list)
    for i in range(len(frasi)):
        gruppi_map[ur.trova(i)].append(i)
    gruppi = [m for m in gruppi_map.values() if len(m) > 1]
    gruppi.sort(key=lambda m: (-len(m), frasi[m[0]][0], frasi[m[0]][1]))

    # Coppie simili: sotto soglia, non nello stesso gruppo; una per coppia di gruppi.
    migliori: dict[tuple[int, int], list] = {}
    for pt, i, j in coppie:
        if pt >= args.soglia:
            continue
        a, b = ur.trova(i), ur.trova(j)
        if a == b:
            continue
        chiave = (min(a, b), max(a, b))
        if chiave not in migliori:
            migliori[chiave] = [pt, i, j, 1]
        else:
            migliori[chiave][3] += 1
            if pt > migliori[chiave][0]:
                migliori[chiave][:3] = [pt, i, j]
    simili = sorted(migliori.values(), key=lambda x: (-x[0], frasi[x[1]][0], frasi[x[1]][1]))

    def pos(i: int) -> str:
        return "%s:%d" % (abbrevia(frasi[i][0]), frasi[i][1])

    out = []
    out.append("# Rapporto duplicati\n")
    out.append("## Riepilogo\n")
    out.append("- File letti: %d" % len(file_letti))
    if non_trovati:
        out.append("- Non trovati: " + ", ".join("`%s`" % abbrevia(p) for p in non_trovati))
    out.append("- Caratteri: %d (stima token: %d)" % (caratteri, caratteri // 4))
    out.append("- Frasi analizzate: %d" % len(frasi))
    out.append("- Frasi scartate (troppo corte o fatte di percorsi e versioni): %d" % scartate)
    out.append("- Frasi escluse da eccezioni: %d" % escluse_eccezioni)
    out.append("- Gruppi quasi uguali (somiglianza almeno %s): %d" % (args.soglia, len(gruppi)))
    out.append("- Coppie simili (somiglianza tra %s e %s): %d" % (args.soglia_bassa, args.soglia, len(simili)))
    out.append("")

    out.append("## Quasi uguali\n")
    if not gruppi:
        out.append("Nessun gruppo.\n")
    for k, membri in enumerate(gruppi, 1):
        varianti: dict[str, list[int]] = {}
        for i in membri:
            varianti.setdefault(frasi[i][2], []).append(i)
        out.append("### Gruppo %d: %d posti\n" % (k, len(membri)))
        if len(varianti) == 1:
            out.append("> " + accorcia(next(iter(varianti))))
            out.append("")
            for i in membri:
                out.append("- `%s`" % pos(i))
        else:
            for testo, idx in varianti.items():
                out.append("- " + ", ".join("`%s`" % pos(i) for i in idx))
                out.append("  > " + accorcia(testo))
        out.append("")

    out.append("## Simili\n")
    if not simili:
        out.append("Nessuna coppia.\n")
    for k, (pt, i, j, n) in enumerate(simili, 1):
        extra = "" if n == 1 else " (e altre %d coppie con gli stessi gruppi)" % (n - 1)
        out.append("### %d. somiglianza %.2f%s\n" % (k, pt, extra))
        out.append("- `%s`: %s" % (pos(i), accorcia(frasi[i][2])))
        out.append("- `%s`: %s" % (pos(j), accorcia(frasi[j][2])))
        out.append("")

    sys.stdout.write("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
