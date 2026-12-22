#!/usr/bin/python3 -I
# -*- coding: utf-8 -*-
"""Metriche per task, ricavate dal blocco yaml dei file task e dalle sessioni.

Legge ~/projects e ~/.claude/projects (sola lettura): scrive una tabella markdown su
stdout e, se chiesto, un CSV con una riga per task.

    metriche-task.py DA A [--progetto NOME] [--csv FILE] [--sessioni DIR] [--progetti DIR]

DA e A sono date AAAA-MM-GG, ora locale, estremi compresi.
"""
import argparse
import collections
import csv
import datetime as dt
import glob
import importlib.util
import json
import math
import os
import re
import statistics
import sys

sys.dont_write_bytecode = True  # niente __pycache__ accanto agli script


def carica_consumi():
    """Le funzioni di lettura delle sessioni stanno in consumi-agenti.py, qui accanto."""
    percorso = os.path.join(os.path.dirname(os.path.realpath(__file__)),
                            "consumi-agenti.py")
    spec = importlib.util.spec_from_file_location("consumi_agenti", percorso)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


consumi = carica_consumi()

ESCLUSE = ("_template", "_standards", "_archivio", "worktrees")
ESECUTORI = ("backend", "frontend", "mobile", "database", "devops", "documentation",
             "design")
CONTROLLI = ("reviewer", "test", "security")
PESI = ("XS", "S", "M", "L")
RUOLI = ("esecutore", "reviewer", "test", "security")
# test e security senza modalità nel prompt: non si indovina il ruolo, si contano a parte
SENZA_MODO = "senza_modalita"
CAMPI_CSV = (["progetto", "feature", "id", "peso_iniziale", "peso_finale", "rischi",
              "tentativi", "stato", "ritrovato", "inizio", "fine", "minuti_totali",
              "minuti_esecutore", "minuti_controlli"]
             + ["lanci_" + r for r in RUOLI + (SENZA_MODO,)])
# errori che un file di sessione di forma inattesa può far uscire durante la lettura
FORMA_INATTESA = (AttributeError, TypeError, ValueError, KeyError, OverflowError,
                  RecursionError, OSError)

# modalità: "modalità check", "Mode: check", "mode \x60review\x60" oppure "\x60check\x60 mode"
MODI = r"(task|check|review|feature_end)"
RE_MODO = (re.compile(r"(?i)\bmodalit(?:à|a')[\s:=*\x60\"'«]*%s\b" % MODI),
           re.compile(r"(?i)\bmode\b[ \t:=*\x60\"'«]*%s\b" % MODI),
           re.compile(r"(?i)\b%s[\x60*\"'»]*[ \t]+mode\b" % MODI))

NOME = r"[\w.-]+"
ID = r"\d{3}[a-z]?(?:-bis(?![\w]))?"
# dopo l'id non ci sono lettere né un altro id: "001-007" è un intervallo, non un file
FINE_ID = r"(?![\w])(?![-–]\d{3})"
# percorso completo: [progetto/]features/<feature>/tasks/<id>...
RE_PERCORSO = re.compile(r"(?:(%s)/)?features/(%s(?:/%s)*?)/tasks/(%s)%s"
                         % (NOME, NOME, NOME, ID, FINE_ID))
# "tasks/<id>-...": la feature è quella nominata prima
RE_TASKS = re.compile(r"(?<![\w-])tasks/(%s)%s" % (ID, FINE_ID))
# "il solo file che inizia con 008-", "(file che inizia per 031"
RE_INIZIA = re.compile(r"(?i)\bfile\b[^.\n]{0,30}?inizia\s+(?:con|per)\s+[\x60«\"']?(%s)" % ID)
# "task 031 della feature <feature>"
RE_DELLA = re.compile(r"(?i)\btask\s+[\x60«\"]?(%s)[\x60»\"]?\s+(?:della|di|nella)\s+feature"
                      r"\s+[\x60«\"]?(%s)" % (ID, NOME))
# ramo del task: "task/<feature>/<id>", usato solo se non è citato nessun file
RE_RAMO = re.compile(r"(?<![\w/.-])task/(%s)/(%s)(?![\w])" % (NOME, ID))
RE_FEATURE = re.compile(r"(?:(%s)/)?features/(%s(?:/%s)*)" % (NOME, NOME, NOME))

# più task insieme: tra due riferimenti solo congiunzioni, oppure "due task" prima
RE_UNITI = re.compile(r"^[\s\x60»\")\]]*(?:(?:,|;|\+|e\b|ed\b|and\b|poi\b|e\s+poi\b)[\s,]*"
                      r"(?:poi\s+)?)?"
                      r"(?:(?:\n\s*)?(?:[-*•]|\d\.)\s+)?[\x60«\"(]*$")
RE_NUMERO_UNITO = re.compile(r"^[^\s,;)]*\s*(?:,|e|ed|and|\+)\s+[\x60«]?%s(?![\w%%])" % ID)
RE_PIU_TASK = re.compile(r"(?i)\b(?:due|tre|quattro|cinque)\s+task\b|"
                         r"\b(?:revisione|controllo|verifica)\s+dei\s+task\b|"
                         r"\b(?:controlla|rivedi|esegui|revisiona)\s+i\s+task\b")
# il riferimento subito dopo queste parole è contesto, non il task del lancio
RE_CONTESTO = re.compile(r"(?i)(?:\bvedi|\bfont[ei]|\bcome\s+(?:per\s+il|nel|il)|\bcontesto|"
                         r"\bmodello|\bprecedent\w+|\bdipende\s+da(?:l)?|\bdipendenz[ae]|"
                         r"\bleggi\s+prima|\bschema\s+d(?:i|el)|\bsame\s+pattern\s+as)\b"
                         r"(?:[^\n.;]{0,25}|[^\n.;]{0,25}:[ \t]*\n[\s\x60*•-]*)$")
# il riferimento introdotto da queste parole è il task del lancio, ovunque stia
RE_BERSAGLIO = re.compile(r"(?i)(?:\btask\s*:|\btask\s+(?:attuale|corrente|da\s+eseguire)|"
                          r"\bil\s+tuo\s+task\s+(?:è|e'))[^\n.;]{0,25}$")
# "dipende dal task: ..." non indica il task del lancio
RE_NON_BERSAGLIO = re.compile(r"(?i)\b(?:dipende\s+dal|(?:dipendenz[ae]|modello|schema|"
                              r"contesto|fonte)\s+(?:dal|del))\s*$")


# ---------------------------------------------------------------- file dei task

def valore_yaml(testo):
    testo = testo.strip()
    if testo[:1] in ("'", '"'):
        fine = testo.find(testo[0], 1)
        return testo[1:fine] if fine > 0 else testo[1:]
    testo = re.split(r"(?:^|\s)#", testo)[0].strip()
    if testo.startswith("[") and testo.endswith("]"):
        return [v.strip().strip("'\"") for v in testo[1:-1].split(",") if v.strip()]
    return testo


def leggi_yaml(testo):
    """Il blocco yaml del task (recintato, o in testa tra righe ---) come dizionario
    piatto; None se manca."""
    blocco = (re.search(r"(?ms)^\x60\x60\x60ya?ml[ \t]*\n(.*?)^\x60\x60\x60", testo)
              or re.match(r"(?s)\s*---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)", testo))
    if not blocco:
        return None
    dati, chiave = {}, None
    for riga in blocco.group(1).splitlines():
        voce = re.match(r"([A-Za-z_]\w*)\s*:(.*)$", riga)
        if voce:
            chiave = voce.group(1)
            dati[chiave] = valore_yaml(voce.group(2))
            continue
        elemento = re.match(r"\s*-\s+(.*)$", riga)
        if elemento and chiave and (dati[chiave] == "" or isinstance(dati[chiave], list)):
            dati[chiave] = (dati[chiave] or []) + [valore_yaml(elemento.group(1))]
    return dati


def leggi_task(radice):
    """{(progetto, feature, id): task} dai file features/<feature>/tasks/<id>-<nome>.md."""
    task, scarti, progetti = {}, collections.Counter(), []
    for progetto in sorted(os.listdir(radice)):
        cartella = os.path.join(radice, progetto)
        if progetto in ESCLUSE or not os.path.isdir(cartella):
            continue
        progetti.append(progetto)
        base = os.path.join(cartella, "features")
        for qui, sotto, nomi in os.walk(base):
            sotto[:] = [s for s in sotto if s not in ESCLUSE]
            if os.path.basename(qui) != "tasks" or qui == base:
                continue
            feature = os.path.relpath(os.path.dirname(qui), base).replace(os.sep, "/")
            for nome in sorted(nomi):
                numero = re.match(r"(%s)-.*\.md$" % ID, nome)
                if not numero:
                    continue
                chiave = (progetto, feature, numero.group(1))
                if chiave in task:
                    scarti["id_doppi"] += 1
                    continue
                try:
                    with open(os.path.join(qui, nome), encoding="utf-8-sig",
                              errors="replace") as flusso:
                        dati = leggi_yaml(flusso.read())
                except OSError:
                    dati = None
                if dati is None:
                    scarti["senza_yaml"] += 1
                elif not all(dati.get(c) for c in ("weight", "status")):
                    scarti["yaml_incompleto"] += 1
                task[chiave] = dati or {}
    return task, scarti, progetti


# ---------------------------------------------------------------- attribuzione

class Indice(object):
    def __init__(self, task, progetti):
        self.task = task
        self.progetti = set(progetti)
        self.per_feature = collections.defaultdict(set)
        for progetto, feature, _ in task:
            self.per_feature[feature].add(progetto)

    def nomina(self, prompt):
        """Le feature nominate con il percorso: (posizione, progetto o None, feature)."""
        trovate = []
        for m in RE_FEATURE.finditer(prompt):
            parti = m.group(2).rstrip(".").split("/")
            for n in range(len(parti), 0, -1):
                feature = "/".join(parti[:n])
                if feature in self.per_feature:
                    progetto = m.group(1) if m.group(1) in self.progetti else None
                    trovate.append((m.start(), progetto, feature))
                    break
        return trovate

    def riferimenti(self, prompt):
        """I file di task citati: (inizio, fine, progetto, feature, id), in ordine."""
        nominate = self.nomina(prompt)

        def contesto(pos):
            prima = [(p, f) for s, p, f in nominate if s <= pos]
            if prima:
                return prima[-1]
            uniche = {(p, f) for _, p, f in nominate}
            return uniche.pop() if len(uniche) == 1 else (None, None)

        trovati, presi = [], []
        for m in RE_PERCORSO.finditer(prompt):
            progetto = m.group(1) if m.group(1) in self.progetti else None
            trovati.append((m.start(), m.end(), progetto, m.group(2), m.group(3)))
            presi.append((m.start(), m.end()))
        for m in RE_DELLA.finditer(prompt):
            trovati.append((m.start(), m.end(), None, m.group(2).rstrip("."), m.group(1)))
            presi.append((m.start(), m.end()))
        for m in RE_TASKS.finditer(prompt):
            if not any(a <= m.start() < b for a, b in presi):
                progetto, feature = contesto(m.start())
                trovati.append((m.start(), m.end(), progetto, feature, m.group(1)))
        for m in RE_INIZIA.finditer(prompt):
            if "tasks" not in prompt[max(0, m.start() - 200):m.end() + 200]:
                continue
            vicine = [(abs(s - m.start()), p, f) for s, p, f in nominate
                      if -200 <= s - m.start() <= 250]
            progetto, feature = (min(vicine, key=lambda v: v[0])[1:] if vicine
                                 else contesto(m.start()))
            trovati.append((m.start(), m.end(), progetto, feature, m.group(1)))
        return sorted(trovati, key=lambda r: r[0])

    def risolvi(self, progetto, feature, numero, prompt, cwd):
        """La chiave del task, oppure None se il file non c'è o il progetto è ambiguo."""
        if feature is None:
            return None
        candidati = [p for p in self.per_feature.get(feature, ())
                     if (p, feature, numero) in self.task]
        if progetto:
            candidati = [p for p in candidati if p == progetto]
        if len(candidati) > 1:
            candidati = [p for p in candidati
                         if re.search(r"projects/%s(?![\w-])" % re.escape(p), prompt)
                         or re.search(r"/%s(?:/|$)" % re.escape(p), cwd)] or candidati
        return (candidati[0], feature, numero) if len(candidati) == 1 else None

    def attribuisci(self, prompt, cwd):
        """(chiave del task, forma) oppure (None, motivo)."""
        rif = self.riferimenti(prompt)
        if not rif:
            rami = {(f, n) for f, n in RE_RAMO.findall(prompt)}
            if len(rami) != 1:
                return None, "nessun task citato" if not rami else "più task insieme"
            feature, numero = rami.pop()
            chiave = self.risolvi(None, feature, numero, prompt, cwd)
            return (chiave, "ramo") if chiave else (None, "nessun task citato")

        # per ogni citazione: dove sta e come è introdotta, "b" bersaglio, "c" contesto
        bordi = [(inizio_del_percorso(prompt, r[0]), fine_del_nome(prompt, r[1]))
                 for r in rif]
        uniti = [bool(RE_UNITI.match(prompt[a[1]:max(a[1], b[0])]))
                 for a, b in zip(bordi, bordi[1:])]
        classi = []
        for n, (inizio, _) in enumerate(bordi):
            classe = introduzione(prompt, inizio, bordi[n - 1][1] if n else 0)
            # in "vedi A e B" anche B è contesto
            if not classe and n and uniti[n - 1] and classi[n - 1] == "c":
                classe = "c"
            classi.append(classe)

        # un solo elemento per task, nell'ordine della prima citazione
        voci = []
        for n, (_, _, progetto, feature, numero) in enumerate(rif):
            chiave = self.risolvi(progetto, feature, numero, prompt, cwd)
            voce = next((v for v in voci if v["nome"][2] == numero
                         and v["nome"][1] in (feature, None)), None)
            if voce is None:
                voci.append({"n": n, "nome": chiave or (progetto, feature, numero),
                             "chiave": chiave, "classi": [classi[n]]})
                continue
            if classi[n] == "b" and "b" not in voce["classi"]:
                voce["n"] = n
            voce["classi"].append(classi[n])

        bersagli = [v for v in voci if "b" in v["classi"]]
        candidati = [v for v in voci if set(v["classi"]) != {"c"}]
        if not candidati:
            return None, "solo come riferimento"
        scelto = (bersagli or candidati)[0]
        n = scelto["n"]
        # un solo bersaglio vince sugli altri file citati, salvo che sia unito a uno di loro
        if len(bersagli) != 1 and RE_PIU_TASK.search(prompt[:rif[0][0]][-200:]):
            return None, "più task insieme"
        if (RE_NUMERO_UNITO.match(prompt[rif[n][1]:])
                or n < len(uniti) and uniti[n] and rif[n + 1][4] != rif[n][4]):
            return None, "più task insieme"
        if not bersagli and scelto is not voci[0] and len(candidati) > 1:
            return None, "ambiguo"
        if scelto["chiave"] is None:
            progetto, feature, numero = scelto["nome"]
            omonimi = sum((p, feature, numero) in self.task
                          for p in self.per_feature.get(feature, ()))
            return None, "ambiguo" if omonimi > 1 else "task citato senza file"
        return scelto["chiave"], "file"


def inizio_del_percorso(prompt, pos):
    """L'inizio del percorso che contiene pos."""
    while pos > 0 and prompt[pos - 1] not in " \t\n\x60«\"(":
        pos -= 1
    return pos


def fine_del_nome(prompt, pos):
    """La fine del nome di file che comincia prima di pos."""
    return re.compile(r"[^\s,;)\x60»]*").match(prompt, pos).end()


def introduzione(prompt, inizio, limite):
    """"b" se le parole prima del percorso indicano il task del lancio, "c" se lo
    presentano come riferimento, "" se non dicono nulla. Non si guarda oltre il
    percorso precedente, che finisce in limite."""
    testo = prompt[max(limite, inizio - 90):inizio].rstrip("\x60«\"(")
    bersaglio = RE_BERSAGLIO.search(testo)
    if bersaglio and not RE_NON_BERSAGLIO.search(testo[:bersaglio.start()]):
        return "b"
    return "c" if bersaglio or RE_CONTESTO.search(testo) else ""


# ---------------------------------------------------------------- sessioni

def prompt_di(percorso):
    """(istante del primo messaggio, prompt di lancio, cwd) senza leggere tutto il file."""
    inizio = None
    with open(percorso, encoding="utf-8", errors="replace") as flusso:
        for riga in flusso:
            try:
                o = json.loads(riga)
                tipo = o.get("type")
            except (ValueError, AttributeError):
                continue
            if tipo not in ("user", "assistant"):
                continue
            t = consumi.istante(o.get("timestamp"))
            if t is None:
                continue
            inizio = t if inizio is None else min(inizio, t)
            messaggio, cwd = o.get("message") or {}, o.get("cwd") or ""
            contenuto = messaggio.get("content") or ""
            if not (isinstance(cwd, str) and isinstance(contenuto, (str, list))
                    and all(isinstance(x.get("text", ""), str) for x in contenuto
                            if isinstance(x, dict))):
                raise ValueError("forma inattesa")
            if tipo == "user" and not (isinstance(contenuto, list) and any(
                    isinstance(x, dict) and x.get("type") == "tool_result"
                    for x in contenuto)):
                return inizio, consumi.testo_di(contenuto), cwd
    return inizio, "", ""


def tratti(eventi):
    """Intervalli di attività, con la stessa regola di consumi.durata: non contano le
    attese di un messaggio e i silenzi lunghi."""
    eventi = sorted(eventi, key=lambda e: e[0])
    return [(prima[0], dopo[0]) for prima, dopo in zip(eventi, eventi[1:])
            if not dopo[1] and dopo[0] - prima[0] <= consumi.SILENZIO_MAX]


def unione(intervalli):
    """Secondi coperti da almeno un intervallo."""
    totale, fino = 0.0, None
    for inizio, fine in sorted(intervalli):
        if fino is None or inizio > fino:
            totale += fine - inizio
            fino = fine
        elif fine > fino:
            totale += fine - fino
            fino = fine
    return totale


def modalita(prompt):
    """La prima modalità indicata all'inizio del prompt, "" se non ce n'è."""
    trovate = [m for m in (rx.search(prompt[:1500]) for rx in RE_MODO) if m]
    return min(trovate, key=lambda m: m.start()).group(1).lower() if trovate else ""


def ruolo(tipo, modo):
    if tipo in ESECUTORI:
        return "esecutore"
    if tipo == "reviewer":
        return "reviewer"
    if modo == "task":
        return "esecutore"
    return tipo if modo in ("check", "review") else SENZA_MODO


def leggi_meta(copie):
    for percorso in copie:
        try:
            with open(percorso[:-len(".jsonl")] + ".meta.json", encoding="utf-8") as m:
                meta = json.load(m)
        except (OSError, ValueError):
            continue
        if not (isinstance(meta, dict)
                and isinstance(meta.get("agentType") or "", str)):
            raise ValueError("forma inattesa")
        return meta
    return {}


def attivita(copie):
    """I tratti di attività di un lancio, da tutte le sue copie."""
    eventi = set()
    for percorso in copie:
        f = consumi.File(percorso, True)
        consumi.leggi(f, {}, {}, collections.Counter())
        eventi.update((e[0], e[1]) for e in f.eventi)
    return tratti(eventi)


def raccogli_lanci(radice, indice):
    """I lanci di esecutori e controlli, attribuiti e no."""
    percorsi = glob.glob(os.path.join(radice, "*", "*", "subagents", "**",
                                      "agent-*.jsonl"), recursive=True)
    if not percorsi:
        sys.exit("Nessuna sessione di subagente in %s" % radice)
    # lo stesso agente copiato in un'altra sessione è un solo lancio
    per_agente = collections.defaultdict(list)
    for percorso in sorted(percorsi):
        per_agente[os.path.basename(percorso)].append(percorso)

    lanci, scarti = [], collections.Counter()
    piu_vecchio = min(os.path.getmtime(p) for p in percorsi)
    for copie in per_agente.values():
        try:
            tipo = leggi_meta(copie).get("agentType")
            if not tipo:
                scarti["senza_tipo"] += 1
                continue
            if tipo not in ESECUTORI + CONTROLLI:
                continue
            inizio, prompt, cwd = min(
                (prompt_di(p) for p in copie),
                key=lambda x: x[0] if x[0] is not None else math.inf)
        except FORMA_INATTESA:
            scarti["forma_inattesa"] += 1
            continue
        if inizio is None:
            scarti["file_vuoti"] += 1
            continue
        modo = modalita(prompt)
        if modo == "feature_end" and tipo in CONTROLLI:
            chiave, forma = None, "fine feature"
        else:
            chiave, forma = indice.attribuisci(prompt, cwd)
        lancio = {"copie": copie, "tipo": tipo, "modo": modo, "inizio": inizio,
                  "prompt": prompt, "cwd": cwd, "chiave": chiave, "forma": forma}
        if chiave:
            try:
                lancio["tratti"] = attivita(copie)
            except FORMA_INATTESA:
                scarti["forma_inattesa"] += 1
                continue
            lancio["fine"] = max([b for _, b in lancio["tratti"]] + [inizio])
        lanci.append(lancio)
    return lanci, scarti, piu_vecchio


# ---------------------------------------------------------------- righe per task

def riga_task(chiave, dati, lanci):
    rischi = dati.get("risk") or []
    if rischi in ("none", "nessuno"):
        rischi = []
    riga = {
        "progetto": chiave[0], "feature": chiave[1], "id": chiave[2],
        "peso_iniziale": dati.get("weight_assigned") or "",
        "peso_finale": dati.get("weight") or "",
        "rischi": rischi if isinstance(rischi, str) else " ".join(rischi),
        "tentativi": dati.get("attempts", ""),
        "stato": dati.get("status") or "",
        "ritrovato": "sì" if lanci else "no",
    }
    for campo in ("inizio", "fine", "minuti_totali", "minuti_esecutore",
                  "minuti_controlli") + tuple("lanci_" + r for r in RUOLI + (SENZA_MODO,)):
        riga[campo] = None
    if not lanci:
        return riga
    per_ruolo = collections.defaultdict(list)
    for lancio in lanci:
        per_ruolo[ruolo(lancio["tipo"], lancio["modo"])].append(lancio)
    for r in RUOLI + (SENZA_MODO,):
        riga["lanci_" + r] = len(per_ruolo[r])
    riga["fine"] = max(x["fine"] for x in lanci)
    esecutori = per_ruolo["esecutore"]
    if esecutori:
        riga["inizio"] = min(x["inizio"] for x in esecutori)
        riga["minuti_totali"] = (riga["fine"] - riga["inizio"]) / 60.0
        riga["minuti_esecutore"] = unione([t for x in esecutori for t in x["tratti"]]) / 60.0
    controlli = [x for r in CONTROLLI for x in per_ruolo[r]]
    if controlli:
        riga["minuti_controlli"] = unione([t for x in controlli for t in x["tratti"]]) / 60.0
    return riga


def seleziona(task, lanci, da, a, progetto):
    """Le righe dei task che cominciano nell'intervallo."""
    per_task = collections.defaultdict(list)
    for lancio in lanci:
        if lancio["chiave"]:
            per_task[lancio["chiave"]].append(lancio)
    righe, senza_data = [], 0
    primo, ultimo = dt.date.fromtimestamp(da), dt.date.fromtimestamp(a - 1)
    for chiave, dati in sorted(task.items()):
        if progetto and chiave[0] != progetto:
            continue
        miei = per_task.get(chiave, [])
        if miei:
            esecutori = [x["inizio"] for x in miei
                         if ruolo(x["tipo"], x["modo"]) == "esecutore"]
            if not da <= min(esecutori or [x["inizio"] for x in miei]) < a:
                continue
        else:
            giorno = re.match(r"\s*(\d{4}-\d\d-\d\d)", str(dati.get("started_at") or ""))
            try:
                giorno = dt.date.fromisoformat(giorno.group(1))
            except (AttributeError, ValueError):
                senza_data += dati.get("status") != "todo"
                continue
            if not primo <= giorno <= ultimo:
                continue
        righe.append(riga_task(chiave, dati, miei))
    return righe, senza_data


# ---------------------------------------------------------------- uscita

def p90(valori):
    """Percentile per rango: il più piccolo valore che copre il 90% dei casi."""
    return sorted(valori)[int(math.ceil(0.9 * len(valori))) - 1]


def misura(valori, funzione):
    return "%.1f (n=%d)" % (funzione(valori), len(valori)) if valori else "- (n=0)"


def riepilogo(gruppo):
    def valori(campo):
        return [r[campo] for r in gruppo if r[campo] is not None]

    con_esecutore = [r for r in gruppo if r["lanci_esecutore"]]
    pesati = [r for r in gruppo
              if r["peso_iniziale"] in PESI and r["peso_finale"] in PESI]
    alzati = sum(PESI.index(r["peso_finale"]) > PESI.index(r["peso_iniziale"])
                 for r in pesati)
    return [len(gruppo), sum(r["ritrovato"] == "sì" for r in gruppo),
            misura(valori("minuti_totali"), statistics.median),
            misura(valori("minuti_totali"), p90),
            misura(valori("minuti_controlli"), statistics.median),
            "%d su %d" % (sum(r["lanci_esecutore"] > 1 for r in con_esecutore),
                          len(con_esecutore)),
            "%d su %d" % (alzati, len(pesati))]


def stampa(righe, lanci, scarti_task, scarti, senza_data, piu_vecchio, args, da, a):
    print("# Metriche per task dal %s al %s%s" % (
        args.da, args.a, ", progetto %s" % args.progetto if args.progetto else ""))
    gruppi = collections.defaultdict(list)
    for r in righe:
        gruppi[r["peso_finale"] if r["peso_finale"] in PESI else "non indicato"].append(r)
    corpo = [[peso] + riepilogo(gruppi[peso])
             for peso in PESI + ("non indicato",) if peso in gruppi]
    corpo.append(["**totale**"] + riepilogo(righe))
    consumi.tabella("Riepilogo per peso finale", [
        "peso", "task", "ritrovati", "inizio-fine mediana (min)", "inizio-fine p90 (min)",
        "controlli mediana (min)", "più lanci di esecutore", "peso alzato"],
        corpo, (0,))

    in_progetto = lambda c: True
    in_prompt = in_progetto
    if args.progetto:
        in_progetto, in_prompt = consumi.filtro_progetto(args.progetto)
    nel_periodo = [x for x in lanci if da <= x["inizio"] < a and (
        x["chiave"][0] == args.progetto if args.progetto and x["chiave"]
        else in_prompt(x["prompt"]) or in_progetto(x["cwd"]))]
    motivi = ("nessun task citato", "solo come riferimento", "più task insieme", "ambiguo",
              "task citato senza file", "fine feature")
    corpo = []
    for tipo in ESECUTORI + CONTROLLI:
        miei = [x for x in nel_periodo if x["tipo"] == tipo]
        fuori = collections.Counter(x["forma"] for x in miei if not x["chiave"])
        if miei:
            corpo.append([tipo, len(miei), sum(fuori.values())]
                         + [fuori[m] for m in motivi])
    consumi.tabella("Lanci non attribuiti a un task", [
        "agente", "lanci nel periodo", "non attribuiti"] + list(motivi), corpo, (0,))
    forme = collections.Counter(x["forma"] for x in nel_periodo if x["chiave"])
    print("\nAttribuiti: %d per il file del task citato nel prompt, %d solo per il ramo "
          "\x60task/<feature>/<id>\x60." % (forme["file"], forme["ramo"]))

    persi = [r for r in righe if r["ritrovato"] == "no"]
    print("\n## Task non ritrovati\n")
    print("%d task con \x60started_at\x60 nel periodo senza nessun lancio attribuito."
          % len(persi))
    for r in persi:
        print("- %s / %s / %s (%s, %s)" % (r["progetto"], r["feature"], r["id"],
                                          r["peso_finale"] or "peso non indicato",
                                          r["stato"] or "stato non indicato"))

    print("\n## Cosa non è misurato\n")
    note = [
        "Il lavoro fatto dalla sessione principale: coordinamento, commit, suite completa, "
        "unione. Entra solo nei minuti da inizio a fine; un task fatto per intero dal "
        "coordinatore risulta non ritrovato.",
        "I minuti da inizio a fine sono di orologio: comprendono le attese dell'utente, le "
        "pause e le correzioni fatte nei giorni successivi.",
        "I minuti di esecutore e di controlli escludono le attese di un messaggio e i "
        "silenzi oltre %d minuti, compresi i comandi più lunghi di così."
        % (consumi.SILENZIO_MAX // 60),
        "Un lancio si attribuisce dal prompt di lancio: un agente ripreso per un altro task "
        "resta sul primo, e i lanci non attribuiti non entrano in nessun task.",
        "Challenger, architect, planner, triage, analista e gli agenti generici non sono "
        "contati tra i lanci di un task.",
        "Le sessioni cancellate, a mano o da Claude Code perché più vecchie di "
        "\x60cleanupPeriodDays\x60: i loro task risultano non ritrovati.",
        "Tentativi, peso, rischi e stato sono quelli scritti nel file del task oggi, non "
        "misurati.",
    ]
    voci = [
        (sum(r["lanci_" + SENZA_MODO] or 0 for r in righe),
         "Lanci di test o security senza modalità nel prompt, attribuiti a un task del "
         "periodo ma non contati né come esecutore né come controllo: restano fuori dai "
         "loro minuti e contano solo per la fine"),
        (senza_data, "Task non \x60todo\x60 senza lanci e senza \x60started_at\x60 leggibile, "
                     "quindi fuori da ogni periodo (su tutti i task, non solo su questo)"),
        (scarti_task["senza_yaml"], "File di task senza blocco yaml, in tutti i periodi"),
        (scarti_task["yaml_incompleto"], "File di task con yaml senza \x60weight\x60 o "
                                         "\x60status\x60, in tutti i periodi"),
        (scarti_task["id_doppi"], "File di task con un id già usato nella stessa feature, "
                                  "ignorati"),
        (scarti["senza_tipo"], "Subagenti senza tipo nel \x60.meta.json\x60, ignorati"),
        (scarti["file_vuoti"], "File di subagente senza eventi"),
        (scarti["forma_inattesa"], "Subagenti con un file di sessione di forma inattesa o "
                                   "illeggibile, scartati"),
    ]
    note += ["%s: %d." % (testo, n) for n, testo in voci if n]
    if piu_vecchio > da:
        note.append("Il file di sessione più vecchio è del %s: l'intervallo comincia prima e "
                    "può essere incompleto." % dt.date.fromtimestamp(piu_vecchio).isoformat())
    for nota in note:
        print("- " + nota)


def dentro(percorso, cartella):
    """True se percorso sta sotto cartella, anche scritto con maiuscole diverse."""
    if not os.path.isdir(cartella):
        return False
    qui = os.path.dirname(percorso)
    while True:
        if os.path.exists(qui) and os.path.samefile(qui, cartella):
            return True
        if os.path.dirname(qui) == qui:
            return False
        qui = os.path.dirname(qui)


def rifiuto_csv(scritto, destinazione, sessioni):
    """Perché il CSV non si può scrivere lì, oppure None. Si sovrascrive solo un CSV
    di questo script."""
    if not (scritto.lower().endswith(".csv") and destinazione.lower().endswith(".csv")):
        return "il file del CSV deve finire in .csv"
    if destinazione.startswith(sessioni + os.sep) or dentro(destinazione, sessioni):
        return "il CSV non può stare nella cartella delle sessioni"
    if not os.path.isdir(os.path.dirname(destinazione)):
        return "il CSV va scritto in un file di una cartella che esiste"
    if os.path.exists(destinazione):
        prima = None
        if os.path.isfile(destinazione):
            try:
                with open(destinazione, encoding="utf-8", errors="replace") as flusso:
                    prima = flusso.readline(1000).rstrip("\r\n")
            except OSError:
                pass
        if prima != ",".join(CAMPI_CSV):
            return "il file del CSV esiste e non è un CSV di questo script: non lo sovrascrivo"
    return None


def scrivi_csv(percorso, righe):
    with open(percorso, "w", newline="", encoding="utf-8") as uscita:
        w = csv.DictWriter(uscita, CAMPI_CSV)
        w.writeheader()
        for r in righe:
            riga = dict(r)
            for k in ("inizio", "fine"):
                if riga[k] is not None:
                    riga[k] = dt.datetime.fromtimestamp(riga[k]).strftime("%Y-%m-%d %H:%M:%S")
            for k in ("minuti_totali", "minuti_esecutore", "minuti_controlli"):
                if riga[k] is not None:
                    riga[k] = round(riga[k], 1)
            w.writerow(riga)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Metriche per task dai file dei task e dalle "
                                            "sessioni di Claude Code.")
    p.add_argument("da", help="primo giorno, AAAA-MM-GG")
    p.add_argument("a", help="ultimo giorno compreso, AAAA-MM-GG")
    p.add_argument("--progetto", help="nome della cartella del progetto")
    p.add_argument("--csv", help="scrive il dettaglio per task in questo file")
    p.add_argument("--sessioni", default="~/.claude/projects",
                   help="cartella delle sessioni (default: ~/.claude/projects)")
    p.add_argument("--progetti", default="~/projects",
                   help="cartella dei progetti (default: ~/projects)")
    args = p.parse_args()
    try:
        primo = dt.datetime.strptime(args.da, "%Y-%m-%d")
        ultimo = dt.datetime.strptime(args.a, "%Y-%m-%d")
    except ValueError:
        p.error("le date vanno scritte AAAA-MM-GG")
    if ultimo < primo:
        p.error("la data finale precede quella iniziale")
    sessioni = os.path.realpath(os.path.expanduser(args.sessioni))
    radice = os.path.realpath(os.path.expanduser(args.progetti))
    destinazione = None
    if args.csv:
        scritto = os.path.expanduser(args.csv)
        destinazione = os.path.realpath(scritto)
        motivo = rifiuto_csv(scritto, destinazione, sessioni)
        if motivo:
            p.error(motivo)
    if not os.path.isdir(radice):
        p.error("cartella dei progetti inesistente: %s" % args.progetti)

    task, scarti_task, progetti = leggi_task(radice)
    if args.progetto and args.progetto not in progetti:
        p.error("progetto inesistente in %s: %s" % (args.progetti, args.progetto))
    da = primo.timestamp()
    a = (ultimo + dt.timedelta(days=1)).timestamp()
    lanci, scarti, piu_vecchio = raccogli_lanci(sessioni, Indice(task, progetti))
    righe, senza_data = seleziona(task, lanci, da, a, args.progetto)
    stampa(righe, lanci, scarti_task, scarti, senza_data, piu_vecchio, args, da, a)
    if destinazione:
        scrivi_csv(destinazione, righe)


if __name__ == "__main__":
    main()
