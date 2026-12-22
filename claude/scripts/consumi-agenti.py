#!/usr/bin/python3 -I
# -*- coding: utf-8 -*-
"""Token e tempo per agente, dalle sessioni salvate di Claude Code.

Legge ~/.claude/projects (sola lettura) e scrive una tabella markdown su stdout.

    consumi-agenti.py DA A [--progetto NOME|CARTELLA] [--csv FILE] [--sessioni DIR]

DA e A sono date AAAA-MM-GG, ora locale, estremi compresi.
"""
import argparse
import collections
import csv
import datetime as dt
import glob
import json
import os
import re
import statistics
import sys

SILENZIO_MAX = 15 * 60  # secondi: pause più lunghe non contano come durata
CAMPI = ("input_tokens", "output_tokens", "cache_read_input_tokens",
         "cache_creation_input_tokens")
PESI = (1.0, 5.0, 0.1, 1.25)  # convenzione del totale pesato, non un prezzo
MODI = ("brief", "full", "spec", "design", "tasks", "triage", "task", "check",
        "review", "feature_end", "blocked_task", "unplanned_decision", "system",
        "project_setup", "stack_choice", "stack_profile")
RE_MODO = re.compile(
    "(?i)\\bmodalit(?:à|a')[\\s:=*\x60\"'«]*(%s)\\b" % "|".join(MODI))
# righe voluminose senza consumi: non vale la pena decodificarle
SALTA = ('{"type":"api-request', '{"type":"data-flow', '{"type":"attachment"')


class File(object):
    def __init__(self, path, sub):
        self.path = path
        self.sub = sub
        self.tipo = "main"
        self.modo = ""
        self.meta = {}
        self.prompt = None
        self.cwd = collections.Counter()
        self.eventi = []   # (istante, è_un_messaggio_in_arrivo, cwd)
        self.inizio = None


def istante(testo):
    try:
        return dt.datetime.fromisoformat(testo.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return None


def testo_di(contenuto):
    if isinstance(contenuto, str):
        return contenuto
    return " ".join(x.get("text", "") for x in contenuto or []
                    if isinstance(x, dict))


def leggi(f, chiamate, lanci_agent, scarti):
    with open(f.path, encoding="utf-8", errors="replace") as flusso:
        for riga in flusso:
            if not riga.strip():
                continue
            if riga.startswith(SALTA):
                scarti["altro_tipo"] += 1
                continue
            try:
                o = json.loads(riga)
                tipo = o.get("type")
            except (ValueError, AttributeError):
                scarti["non_json"] += 1
                continue
            if tipo not in ("user", "assistant"):
                scarti["altro_tipo"] += 1
                continue
            t = istante(o.get("timestamp"))
            if t is None:
                scarti["senza_orario"] += 1
                continue
            m = o.get("message") or {}
            contenuto = m.get("content")
            cwd = o.get("cwd") or ""
            if f.inizio is None or t < f.inizio:
                f.inizio = t
            if cwd:
                f.cwd[cwd] += 1
            if tipo == "user":
                risultato = isinstance(contenuto, list) and any(
                    isinstance(x, dict) and x.get("type") == "tool_result"
                    for x in contenuto)
                f.eventi.append((t, not risultato, cwd))
                if f.prompt is None and not risultato:
                    f.prompt = testo_di(contenuto)
                continue
            f.eventi.append((t, False, cwd))
            for blocco in contenuto if isinstance(contenuto, list) else []:
                if (isinstance(blocco, dict) and blocco.get("type") == "tool_use"
                        and blocco.get("name") in ("Agent", "Task")):
                    ingresso = blocco.get("input") or {}
                    lanci_agent[blocco.get("id")] = (
                        t, ingresso.get("subagent_type"), ingresso.get("prompt") or "")
            u = m.get("usage")
            if not u:
                scarti["senza_consumo"] += 1
                continue
            valori = [u.get(c) or 0 for c in CAMPI]
            if m.get("model") == "<synthetic>" and not any(valori):
                scarti["sintetiche"] += 1
                continue
            chiave = m.get("id") or o.get("requestId") or o.get("uuid")
            prima = chiamate.get(chiave)
            if prima is None:
                chiamate[chiave] = {"t": t, "f": f, "v": valori, "cwd": cwd,
                                    "modello": m.get("model") or "?"}
                continue
            # stessa risposta su più righe (o copiata in un altro file): si
            # tiene il valore più alto di ogni voce, una volta sola
            scarti["ripetute"] += 1
            if prima["f"] is not f:
                scarti["ripetute_altro_file"] += 1
                if sum(valori) > sum(prima["v"]):
                    prima["f"], prima["cwd"] = f, cwd
            prima["v"] = [max(a, b) for a, b in zip(prima["v"], valori)]
            prima["t"] = min(prima["t"], t)


def filtro_progetto(valore):
    """Ritorna (vale_per_cwd, vale_per_prompt) per il filtro scelto."""
    if not valore:
        return (lambda c: True), (lambda p: True)
    if os.sep in valore or valore.startswith("~"):
        cartella = os.path.abspath(os.path.expanduser(valore))
        casa = os.path.expanduser("~")
        forme = [cartella]
        if cartella.startswith(casa + os.sep):
            forme += ["~" + cartella[len(casa):], "$HOME" + cartella[len(casa):]]
        rx = re.compile("(?:%s)(?![\\w.-])" % "|".join(map(re.escape, forme)))
        return (lambda c: c == cartella or c.startswith(cartella + os.sep),
                lambda p: bool(rx.search(p)))
    nome = re.escape(valore)
    in_cwd = re.compile("/%s(?:/|$)" % nome)
    in_prompt = re.compile("projects/%s(?![\\w-])" % nome)
    return (lambda c: bool(in_cwd.search(c)), lambda p: bool(in_prompt.search(p)))


def durata(eventi):
    """Secondi di lavoro: esclude le attese di un messaggio e i lunghi silenzi."""
    totale = 0.0
    eventi = sorted(eventi, key=lambda e: e[0])
    for prima, dopo in zip(eventi, eventi[1:]):
        salto = dopo[0] - prima[0]
        if not dopo[1] and salto <= SILENZIO_MAX:
            totale += salto
    return totale


def raccogli(radice, da, a, progetto):
    in_cwd, in_prompt = filtro_progetto(progetto)
    principali = glob.glob(os.path.join(radice, "*", "*.jsonl"))
    secondari = glob.glob(os.path.join(radice, "*", "*", "subagents", "**",
                                       "agent-*.jsonl"), recursive=True)
    if not principali and not secondari:
        sys.exit("Nessuna sessione in %s" % radice)
    scarti = collections.Counter()
    chiamate, lanci_agent, files = {}, {}, []
    tutti = [(p, False) for p in principali] + [(p, True) for p in secondari]
    piu_vecchio = min(os.path.getmtime(p) for p, _ in tutti)
    for path, sub in sorted(tutti):
        # un file fermo da prima dell'intervallo non può contenere suoi eventi
        if os.path.getmtime(path) < da:
            continue
        f = File(path, sub)
        if sub:
            try:
                with open(path[:-len(".jsonl")] + ".meta.json", encoding="utf-8") as m:
                    f.meta = json.load(m)
            except (OSError, ValueError):
                scarti["senza_meta"] += 1
        leggi(f, chiamate, lanci_agent, scarti)
        files.append(f)

    con_trascrizione = set()
    for f in files:
        if not f.sub:
            continue
        for campo in ("toolUseId", "enclosingToolUseId"):
            con_trascrizione.add(f.meta.get(campo))
        lancio = lanci_agent.get(f.meta.get("toolUseId"))
        f.tipo = f.meta.get("agentType") or (lancio and lancio[1]) or "general"
        f.prompt = f.prompt or (lancio[2] if lancio else "")
        trovato = RE_MODO.search(f.prompt[:1500])
        f.modo = trovato.group(1).lower() if trovato else ""

    per_file = collections.defaultdict(list)
    for c in chiamate.values():
        per_file[c["f"].path].append(c)

    # progetto prevalente di ogni sessione principale, dai prompt dei suoi agenti
    voti = collections.defaultdict(collections.Counter)
    if progetto:
        for f in files:
            if f.sub and ("projects/" in f.prompt or any(map(in_cwd, f.cwd))):
                sessione = f.path.split(os.sep + "subagents" + os.sep)[0] + ".jsonl"
                voti[sessione][in_prompt(f.prompt) or any(map(in_cwd, f.cwd))] += 1

    unita = []  # una per lancio di subagente o per sessione principale
    for f in files:
        mie = per_file.get(f.path, [])
        if f.sub:
            if f.inizio is None:
                scarti["file_vuoti"] += 1
                continue
            if progetto and not (in_prompt(f.prompt) or any(map(in_cwd, f.cwd))):
                scarti["fuori_progetto"] += da <= f.inizio < a
                continue
            if not da <= f.inizio < a:
                prima = [c for c in mie if f.inizio < da and da <= c["t"] < a]
                if prima:
                    scarti["iniziati_prima"] += 1
                    scarti["token_iniziati_prima"] += sum(sum(c["v"]) for c in prima)
                continue
            eventi = f.eventi
        else:
            intera = voti[f.path][True] > voti[f.path][False]

            def vale(cwd):
                return not progetto or intera or in_cwd(cwd)

            mie = [c for c in mie if da <= c["t"] < a and vale(c["cwd"])]
            if not mie:
                continue
            eventi = [e for e in f.eventi if da <= e[0] < a and vale(e[2])]
        modelli = collections.Counter(c["modello"].replace("claude-", "") for c in mie)
        unita.append({
            "tipo": f.tipo, "modo": f.modo, "file": f.path,
            "v": [sum(c["v"][i] for c in mie) for i in range(4)],
            "chiamate": len(mie),
            "durata": durata(eventi),
            "modello": modelli.most_common(1)[0][0] if modelli else "nessuna chiamata",
        })
        if not mie:
            scarti["lanci_senza_chiamate"] += 1

    for chiave, (t, _, prompt) in lanci_agent.items():
        if da <= t < a and chiave not in con_trascrizione and in_prompt(prompt):
            scarti["agent_senza_trascrizione"] += 1
    return unita, scarti, len(files), piu_vecchio


def riassumi(unita, totale, totale_pesato):
    v = [sum(u["v"][i] for u in unita) for i in range(4)]
    durate = [u["durata"] for u in unita]
    modelli = collections.Counter(u["modello"] for u in unita)
    return {
        "lanci": len(unita),
        "chiamate": sum(u["chiamate"] for u in unita),
        "ingresso": v[0], "uscita": v[1], "letti_cache": v[2], "scritti_cache": v[3],
        "totale": sum(v),
        "quota": 100.0 * sum(v) / totale if totale else 0.0,
        "quota_pesata": (100.0 * sum(x * p for x, p in zip(v, PESI)) / totale_pesato
                         if totale_pesato else 0.0),
        "durata_tot_min": sum(durate) / 60.0,
        "durata_mediana_min": statistics.median(durate) / 60.0 if durate else 0.0,
        "modello": ", ".join("%s x%d" % m for m in modelli.most_common()),
    }


def righe(unita):
    """(tipo, modalità, riassunto): il totale di ogni tipo e poi le sue modalità."""
    totale = sum(sum(u["v"]) for u in unita)
    pesato = sum(x * p for u in unita for x, p in zip(u["v"], PESI))
    per_tipo = collections.defaultdict(list)
    for u in unita:
        per_tipo[u["tipo"]].append(u)
    esito = []
    for tipo, gruppo in sorted(per_tipo.items(),
                               key=lambda g: -sum(sum(u["v"]) for u in g[1])):
        esito.append((tipo, "(tutte)", riassumi(gruppo, totale, pesato)))
        per_modo = collections.defaultdict(list)
        for u in gruppo:
            per_modo[u["modo"] or "non indicata"].append(u)
        if list(per_modo) != ["non indicata"]:
            for modo, g in sorted(per_modo.items()):
                esito.append((tipo, modo, riassumi(g, totale, pesato)))
    return esito, riassumi(unita, totale, pesato)


def milioni(n):
    return "%.3f" % (n / 1e6)


def tabella(titolo, intestazioni, corpo, testi):
    print("\n## %s\n" % titolo)
    print("| " + " | ".join(intestazioni) + " |")
    print("|" + "|".join("---" if i in testi else "---:"
                         for i in range(len(intestazioni))) + "|")
    for riga in corpo:
        print("| " + " | ".join(str(x) for x in riga) + " |")


def celle(r):
    return [r["lanci"], r["chiamate"], milioni(r["ingresso"]), milioni(r["uscita"]),
            milioni(r["letti_cache"]), milioni(r["scritti_cache"]),
            milioni(r["totale"]), "%.1f%%" % r["quota"], "%.1f%%" % r["quota_pesata"],
            "%.1f" % (r["durata_tot_min"] / 60.0), "%.1f" % r["durata_mediana_min"],
            r["modello"]]


def stampa(esito, tutto, scarti, n_file, piu_vecchio, args, da):
    intestazioni = ["lanci", "chiamate", "ingresso (M)", "uscita (M)",
                    "letti cache (M)", "scritti cache (M)", "totale (M)",
                    "quota token", "quota pesata", "durata tot (h)",
                    "mediana (min)", "modello prevalente (lanci)"]
    print("# Consumi per agente dal %s al %s%s" % (
        args.da, args.a, ", progetto %s" % args.progetto if args.progetto else ""))
    print("\nPer \x60main\x60 il conteggio dei lanci è il numero di sessioni. Quota pesata: "
          "lettura cache x0,1, ingresso x1, scrittura cache x1,25, uscita x5 "
          "(convenzione, non un prezzo).")
    corpo = [[t] + celle(r) for t, m, r in esito if m == "(tutte)"]
    corpo.append(["**totale**"] + celle(tutto))
    tabella("Per tipo di agente", ["agente"] + intestazioni, corpo, (0, 12))
    corpo = [[t, m] + celle(r) for t, m, r in esito if m != "(tutte)"]
    if corpo:
        tabella("Per tipo e modalità", ["agente", "modalità"] + intestazioni,
                corpo, (0, 1, 13))

    print("\n## Righe scartate\n")
    voci = [
        ("ripetute", "righe con lo stesso id di risposta, contate una volta "
                     "(di cui %d copiate in un altro file)" % scarti["ripetute_altro_file"]),
        ("sintetiche", "righe \x60<synthetic>\x60 a zero token (scritte dal programma, "
                       "non dal modello)"),
        ("senza_consumo", "risposte senza il campo dei consumi"),
        ("senza_orario", "righe senza orario"),
        ("non_json", "righe non leggibili come JSON"),
        ("altro_tipo", "righe che non sono messaggi (stato, allegati, richieste "
                       "all'API): non portano consumi"),
    ]
    for chiave, testo in voci:
        print("- %d: %s" % (scarti[chiave], testo))
    print("\nFile letti: %d. I conteggi delle righe scartate riguardano tutti i file "
          "letti, anche fuori dall'intervallo." % n_file)

    print("\n## Cosa non è misurato\n")
    note = [
        "Le chiamate che Claude Code non salva come risposte nelle sessioni, per "
        "esempio classificatore dei permessi, titoli e riassunti di compattazione. "
        "Il totale è quindi un limite inferiore.",
        "Il costo in denaro.",
        "Le sessioni cancellate, a mano o da Claude Code perché più vecchie di "
        "\x60cleanupPeriodDays\x60: non lasciano traccia e il totale non le segnala.",
        "La durata esclude le attese di un messaggio (utente, coordinatore, avviso "
        "di un agente) e ogni silenzio oltre %d minuti, compresi i comandi più "
        "lunghi di così. Per \x60main\x60 non comprende quindi l'attesa dei subagenti "
        "in background." % (SILENZIO_MAX // 60),
        "Un subagente è attribuito al giorno in cui parte, con tutti i suoi token; "
        "\x60main\x60 è diviso per orario di ogni risposta.",
        "La modalità è letta dal prompt di lancio («Modalità: X»); se non è scritta "
        "così risulta «non indicata».",
    ]
    if scarti["iniziati_prima"]:
        note.append("Subagenti partiti prima del %s e ancora attivi dopo: %d, con %s M di "
                    "token nell'intervallo, non contati." % (
                        args.da, scarti["iniziati_prima"],
                        milioni(scarti["token_iniziati_prima"])))
    condizionali = [
        ("agent_senza_trascrizione", "Chiamate \x60Agent\x60 nell'intervallo senza "
         "trascrizione (rifiutate, fallite o cancellate), non contate tra i lanci"),
        ("lanci_senza_chiamate", "Lanci senza nessuna risposta del modello"),
        ("senza_meta", "Subagenti senza file \x60.meta.json\x60 (tipo \x60general\x60)"),
        ("file_vuoti", "File di subagente senza eventi"),
    ]
    for chiave, testo in condizionali:
        if scarti[chiave]:
            note.append("%s: %d." % (testo, scarti[chiave]))
    if args.progetto:
        note.append("Filtro progetto: un subagente entra se la cartella di lavoro o il "
                    "prompt indicano il progetto (%d lanci dell'intervallo esclusi). Una "
                    "sessione principale entra intera se la maggioranza dei suoi agenti è "
                    "del progetto, altrimenti solo per le risposte date dentro la sua "
                    "cartella: la divisione di \x60main\x60 tra progetti è approssimata."
                    % scarti["fuori_progetto"])
    if piu_vecchio > da:
        note.append("Il file di sessione più vecchio è del %s: l'intervallo comincia "
                    "prima e può essere incompleto."
                    % dt.date.fromtimestamp(piu_vecchio).isoformat())
    for nota in note:
        print("- " + nota)


def scrivi_csv(percorso, esito):
    campi = ["agente", "modalita", "lanci", "chiamate", "ingresso", "uscita",
             "letti_cache", "scritti_cache", "totale", "quota", "quota_pesata",
             "durata_tot_min", "durata_mediana_min", "modello"]
    with open(percorso, "w", newline="", encoding="utf-8") as uscita:
        w = csv.DictWriter(uscita, campi)
        w.writeheader()
        for tipo, modo, r in esito:
            riga = dict(r, agente=tipo, modalita=modo)
            for k in ("quota", "quota_pesata", "durata_tot_min", "durata_mediana_min"):
                riga[k] = round(riga[k], 2)
            w.writerow(riga)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Token e tempo per agente dalle sessioni "
                                            "salvate di Claude Code.")
    p.add_argument("da", help="primo giorno, AAAA-MM-GG")
    p.add_argument("a", help="ultimo giorno compreso, AAAA-MM-GG")
    p.add_argument("--progetto", help="nome del progetto, o cartella (con / o ~)")
    p.add_argument("--csv", help="scrive anche un CSV in questo file")
    p.add_argument("--sessioni", default="~/.claude/projects",
                   help="cartella delle sessioni (default: ~/.claude/projects)")
    args = p.parse_args()
    try:
        primo = dt.datetime.strptime(args.da, "%Y-%m-%d")
        ultimo = dt.datetime.strptime(args.a, "%Y-%m-%d")
    except ValueError:
        p.error("le date vanno scritte AAAA-MM-GG")
    if ultimo < primo:
        p.error("la data finale precede quella iniziale")
    radice = os.path.realpath(os.path.expanduser(args.sessioni))
    destinazione = None
    if args.csv:
        destinazione = os.path.realpath(os.path.expanduser(args.csv))
        if destinazione.startswith(radice + os.sep):
            p.error("il CSV non può stare nella cartella delle sessioni")
    da = primo.timestamp()
    a = (ultimo + dt.timedelta(days=1)).timestamp()
    unita, scarti, n_file, piu_vecchio = raccogli(radice, da, a, args.progetto)
    esito, tutto = righe(unita)
    stampa(esito, tutto, scarti, n_file, piu_vecchio, args, da)
    if destinazione:
        scrivi_csv(destinazione, esito)


if __name__ == "__main__":
    main()
