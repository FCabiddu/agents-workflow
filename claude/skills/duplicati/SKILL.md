---
name: duplicati
description: Cerca nei file del sistema le frasi quasi uguali, per trovare regole ripetute che possono divergere. Non modifica nulla e stampa un rapporto. Si lancia solo su richiesta dell'utente.
disable-model-invocation: true
argument-hint: "[progetto]"
---

# Controllo delle frasi ripetute

Istruzioni per il main agent. Argomenti: $ARGUMENTS

Lo script `duplicati.py`, accanto a questo file, legge i file `.md` di `~/agents-workflow/claude`, `~/agents-workflow/standards` e `~/agents-workflow/template`, più `~/projects/_personale/CLAUDE.md`. Divide i testi in frasi, ignora frontmatter, blocchi di codice, URL, i metadati brevi «chiave: valore» subito dopo il titolo e le frasi corte, e confronta le frasi tra loro. Non modifica nessun file.

1. Se c'è un argomento, è il nome di un progetto: aggiungi `~/projects/<nome>/project.md` con `--extra`. Non aprire altre cartelle del progetto.
2. Lancia lo script e leggi il rapporto:

   ```
   python3 -I ~/agents-workflow/claude/skills/duplicati/duplicati.py [--extra <file>]
   ```

   Le soglie sono `--soglia` (default 0.8, «Quasi uguali») e `--soglia-bassa` (default 0.5, «Simili»). Con `--eccezioni <file>` usi un altro elenco di frasi ripetute apposta. Con exit 2 l'uso è sbagliato, per esempio un `--extra` che non esiste: leggi il messaggio, correggi il comando e rilancia. Un file o una cartella del perimetro di default che manca non ferma lo script (exit 0): il Riepilogo lo riporta nella riga «Non trovati: …». Se c'è quella riga, dillo all'utente: il rapporto non copre quei percorsi.
3. Nel rapporto, «Quasi uguali» raggruppa le frasi ripetute in più posti, con `percorso:riga`. «Simili» elenca le coppie meno uguali, le più utili per trovare divergenze. Per ogni gruppo o coppia apri i due punti nei file e capisci se la frase è:
   - ripetuta apposta, come una formula che ogni agente deve avere nel proprio file;
   - la stessa regola scritta due volte, con lo stesso contenuto;
   - la stessa regola con contenuto diverso: una divergenza vera.
4. Scarta le frasi ripetute apposta e proponi all'utente di aggiungerle a `eccezioni.txt`, una espressione regolare Python per riga, in modo che il prossimo rapporto non le riporti. Le espressioni si applicano ai pezzi già divisi dallo script su `.`, `;` e `:` seguiti da spazio, non alla frase intera: scrivile in modo che trovino un pezzo, senza contare sul punto o sui due punti che lo hanno chiuso.
5. Per ogni divergenza vera, scrivi all'utente in parole normali i due punti (file e cosa dice ciascuno) e proponi la correzione: tenere la regola in un solo file e rimandarvi dall'altro, oppure allineare i due testi. Le ripetizioni uguali senza divergenza si segnalano in una riga e si lasciano.
6. Riassumi in un solo messaggio: quanti gruppi e coppie hai letto, quali sono divergenze vere, quali proposte di eccezione. Default per tutto: nessuna modifica, resta il rapporto.

Lo script non vede le contraddizioni scritte con parole diverse: un rapporto vuoto non prova che le regole siano coerenti.

Modificare il sistema richiede l'ok dell'utente. Non cambiare file del sistema, compreso `eccezioni.txt`, senza il suo ok.
