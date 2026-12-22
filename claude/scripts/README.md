# Script del sistema di lavoro

## chiudi-task.sh

Chiude un task di una feature M o L: unisce `task/<feature>/<id>` nel ramo della feature, lancia controllo dei tipi, lint e guardie, poi toglie il worktree e cancella il ramo del task. Non vale per XS e S (lo squash in `develop` non lascia i commit antenati). Non rilancia la suite e non fa push.

### Uso

```sh
~/agents-workflow/claude/scripts/chiudi-task.sh \
  --project ~/projects/<progetto>/project.md \
  [--worktree <worktree del task>] \
  <checkout in cui è attivo il ramo della feature> \
  task/<feature>/<id> \
  <ramo della feature> \
  <file con l'esito della suite>
```

Al posto di `--project` si può usare la variabile `PROJECT_MD`. Senza `--worktree` lo script lo trova da `git worktree list`.

Lo script non stampa più la riga per `metrics.md`: le metriche le ricava [`metriche-task.py`](#metriche-taskpy). Le vecchie opzioni di quella riga (`--task`, `--peso-iniziale`, `--peso-finale`, `--rischi`, `--inizio`, `--fine`, `--tentativi`, `--controlli-min`) sono accettate e ignorate, con un avviso su stderr.

### Esito della suite

Due righe, con il commit per intero. Altre righe sono ignorate.

```
commit: <40 caratteri>
exit: 0
```

**Passo obbligatorio: il lavoro dell'esecutore si committa sul ramo del task prima di lanciare la suite.** L'esito lo scrive [`suite.sh`](#suitesh), che lancia la suite nel worktree del task:

```sh
~/agents-workflow/claude/scripts/suite.sh <worktree del task> <file-esito> -- '<comando della suite completa>'
```

La suite non si rilancia se dopo arrivano solo commit di test, per esempio i test aggiunti dal controllo dei test. Lo script accetta che il commit dell'esito sia un antenato della punta del task quando ogni commit successivo tocca solo file di test: nomi `*.test.*` e `*.spec.*`, oppure file dentro cartelle `__tests__`, `tests`, `test`, `e2e`. Stampa l'elenco di quei file e prosegue. Se anche un solo file di quei commit non è di test (compreso il vecchio percorso di un file spostato, o un commit di unione), si ferma e la suite va rilanciata.

### Blocco in project.md

Una sezione con questo titolo esatto e un blocco recintato con le tre righe, tutte obbligatorie:

````markdown
## Comandi di chiusura

```sh
typecheck: npm run typecheck
lint: npm run lint
guards: npx vitest run guard
```
````

- Ogni comando sta su una riga e gira con `bash -o pipefail -c` nella radice del checkout della feature. Può contenere variabili davanti (`NODE_OPTIONS=... npm run lint`) e `&&`.
- Se un controllo non esiste nel progetto si scrive `nessuno`.
- Nessun segreto nel blocco.

### Quando si ferma

| Uscita | Significato | Cosa resta |
|---|---|---|
| 0 | task chiuso | |
| 1 | esito mancante, rosso o non valido per la punta del task, modifiche non salvate nel worktree del task o nel checkout, ramo della feature occupato altrove, blocco dei comandi mancante o errato | nulla è stato toccato |
| 2 | argomenti sbagliati | nulla è stato toccato |
| 3 | unione non riuscita | con conflitti l'unione resta aperta nel checkout |
| 4 | tipi, lint o guardie rossi | unione fatta, ramo e worktree del task conservati |
| 5 | pulizia non completata (worktree bloccato, task avanzato o sporcato durante i controlli) | unione fatta, niente forzato |

Dopo un'uscita 4 o dopo aver chiuso a mano un'unione in conflitto, si rilancia lo stesso comando: se il task è già nella feature lo script salta l'unione, rilancia i controlli e pulisce. L'esito della suite copre il ramo del task, non le correzioni fatte direttamente sul ramo della feature. Una correzione committata sul ramo del task che tocca file non di test richiede un nuovo esito.

Alla rimozione del worktree i link non tracciati verso il checkout (`node_modules`, `.husky/_`) vengono tolti senza toccare la destinazione.

**La rimozione del worktree perde i file ignorati da git** che stanno al suo interno, per esempio catture e `test-results`: se servono, vanno copiati altrove prima di lanciare lo script.

## suite.sh

Lancia la suite completa di un progetto tenendo sveglio il Mac, scrive il file di esito letto da `chiudi-task.sh` e aggiunge una riga di misura.

### Uso

```sh
~/agents-workflow/claude/scripts/suite.sh <worktree> <file-esito> -- <comando della suite...>
```

- Il comando può essere una sola stringa, anche con variabili davanti e `&&`, eseguita con `bash -o pipefail -c`, oppure più argomenti, eseguiti così come sono. In entrambi i casi parte nella radice del worktree, senza input da tastiera.
- `<worktree>` è la radice di un worktree git senza modifiche non salvate. Sono ammessi solo i link non tracciati che puntano dentro il checkout principale (`node_modules`, `.husky/_`).
- Conviene tenere `<file-esito>` fuori dal worktree. Dentro è ammesso solo se esito e log sono ignorati da git, e si perdono quando il worktree viene tolto. La sua cartella deve esistere. Un file tracciato da git, in qualunque repository, è sempre rifiutato.
- L'uscita completa va in `<file-esito>.log`; a schermo restano la coda del log (15 righe se verde, 80 se rossa) e un riassunto.
- Il comando non viene scritto né nella misura né a schermo, perché può contenere valori riservati. Il log contiene ciò che la suite stampa.

### Esito

`suite.sh` toglie l'esito precedente per primo, prima dei controlli su worktree e log, e scrive quello nuovo solo alla fine, con una rinomina. L'esito precedente è quindi tolto anche se poi la suite non parte: worktree inesistente, non valido o sporco, log altrui, esito dentro il worktree non ignorato. Dopo un'interruzione non resta alcun esito. Con argomenti sbagliati (uscita 64) non viene toccato nulla.

È un file di esito, e quindi si può togliere o sovrascrivere, solo un file con una riga `commit: <40 esadecimali>`, una riga `exit: <numero>` e nessun'altra riga oltre a `suite-exit:` e `nota:`. Ogni altro file al posto dell'esito, per esempio un documento che cita quelle righe o un esito scritto a mano con righe in più, ferma lo script senza essere toccato. Lo stesso vale per un `<file-esito>.log` non scritto da `suite.sh`.

Se durante la suite HEAD cambia o il worktree si sporca (anche per un file nuovo non ignorato), l'esito non è verde: con suite verde `exit:` vale 70, con suite rossa resta il codice della suite. In più ci sono le righe `suite-exit:` e `nota:`.

### Codici di uscita

| Uscita | Significato |
|---|---|
| quella della suite | suite eseguita, esito scritto |
| 64 | argomenti sbagliati; nulla è stato toccato |
| 65 | worktree non valido o con modifiche non salvate; suite non lanciata, esito precedente tolto |
| 66 | percorso di esito o log rifiutato; suite non lanciata. Il file rifiutato non è toccato; se il rifiuto riguarda il log, o un esito non ignorato dentro il worktree, l'esito precedente è già tolto |
| 70 | suite verde ma HEAD o worktree cambiati mentre girava |
| 73 | log o file di esito non scrivibile, anche perché durante la suite a quel percorso è comparso un altro file |
| 129, 130, 131, 143 | interrotto con HUP, INT, QUIT, TERM; nessun esito |

Una suite può uscire da sola con gli stessi numeri: gli errori dello script si riconoscono dalle righe `STOP:`, `ERRORE` o `ESITO NON VALIDO`.

### Sonno del Mac

Durante la suite gira un `caffeinate -ims` legato allo script; se manca, lo script avvisa e prosegue. Chiudere il coperchio sospende comunque il Mac, e a batteria la protezione è parziale: tieni il coperchio aperto e l'alimentatore collegato.

Alla fine `pmset -g log` dà numero e secondi di sospensione dentro la finestra della suite: una sospensione va da un evento `Sleep` al primo `Wake` o `DarkWake`. Le altre righe, come `Wake Requests`, non contano. Se il registro non si legge, o comincia dopo la partenza, il valore è `sconosciuto`. Lo script avvisa oltre 30 secondi di sospensione (con suite rossa, i test rossi per tempo scaduto non contano: si rilancia) e oltre 15 minuti di durata.

### Misura

Una riga TSV per suite arrivata in fondo, in `~/projects/system-analysis/consumi/suite.tsv` o nel file indicato da `SUITE_MISURE`, con l'intestazione se il file è nuovo:

```
inizio  fine  durata_s  cartella  commit  exit  vitest_in_corso  carico_1m  sospensioni  sospensione_s  alimentazione  coperchio
```

`exit` è il codice della suite, anche quando l'esito riporta 70. `vitest_in_corso` conta i processi di vitest già attivi alla partenza (compresi npm e i worker, non il numero di suite). `carico_1m`, `alimentazione` e `coperchio` sono letti alla partenza. Se la misura non si scrive, lo script avvisa e l'esito non cambia.

### Limiti

- Non impedisce due suite contemporanee: le conta soltanto. Due lanci sullo stesso file di esito si sovrascrivono.
- Un'interruzione ferma la suite e i processi che ha avviato (fino a circa 10 secondi); con QUIT alla suite arriva TERM. Con `kill -9` sullo script, `caffeinate` finisce ma la suite resta in esecuzione.
- Uno script avviato in secondo piano da una shell senza controllo dei processi ignora INT e QUIT: si ferma con TERM.
- Un cambio di HEAD o del worktree annullato prima della fine della suite non si vede.
- I processi che la suite lascia in esecuzione quando finisce non vengono fermati: lo script avvisa.

## consumi-agenti.py

Misura token e tempo per agente leggendo le sessioni salvate di Claude Code in ~/.claude/projects/ (sola lettura). Serve alle analisi del sistema al posto delle stime. Usa solo il Python di sistema, senza installazioni.

### Uso

```sh
~/agents-workflow/claude/scripts/consumi-agenti.py <da> <a> [--progetto <nome|cartella>] [--csv <file>] [--sessioni <cartella>]
```

- `<da>` e `<a>`: date `AAAA-MM-GG`, ora locale, estremi compresi.
- `--progetto`: un nome (cerca la cartella di lavoro con quel nome o `projects/<nome>` nel prompt) oppure una cartella, con `/` o `~`.
- `--csv`: scrive anche un CSV con i token come numeri interi, una riga per tipo e una per modalità. La riga `(tutte)` è il totale del tipo: non va sommata alle sue modalità.
- `--sessioni`: un'altra cartella di sessioni, per esempio una copia o una con i soli collegamenti a una sessione.

Su stdout: tabella per tipo di agente, tabella per tipo e modalità, righe scartate e cosa non è misurato.

### Come conta

- Un lancio è un file di trascrizione di un subagente; le riprese dello stesso agente restano un lancio. Per `main` è il numero di sessioni con risposte nell'intervallo.
- Il tipo viene dal `.meta.json` del subagente, o dalla chiamata `Agent` della sessione principale; se manca è `general`.
- La modalità viene dal prompt di lancio («Modalità: X»).
- Claude Code scrive la stessa risposta su più righe: conta una volta per id della risposta, in tutti i file, con il valore più alto di ogni voce.
- Un subagente è attribuito al giorno in cui parte; `main` è diviso per orario di ogni risposta.
- La durata esclude le attese di un messaggio e i silenzi oltre 15 minuti.
- La quota pesata (lettura cache x0,1, ingresso x1, scrittura cache x1,25, uscita x5) è una convenzione, non un prezzo.

### Taratura (2026-12-22)

| Cosa | Campione | Confronto | Esito (misurato) |
|---|---|---|---|
| lanci per tipo | 3 sessioni | chiamate `Agent` della sessione principale, contate con `jq` | uguali |
| token per tipo di subagente | 2 sessioni, 6 tipi ciascuna | conteggio separato con `jq` | uguali |
| token totali di una sessione | 2 sessioni | consumi salvati dal programma (`cost-state`) | lo script è sotto dello 0,5% e dello 0,9% |
| lanci e token di due sessioni di novembre | 2 sessioni | rapporto sui consumi del 16 novembre, fatto con un altro codice | lanci (529 e 570) e lettura cache della principale uguali; token pesati dei subagenti uguali in una, +0,3% nell'altra |
| durata | 79 subagenti | durata comunicata da Claude Code | scarto mediano sotto lo 0,1% |

Sui singoli modelli lo scarto dal programma arriva al 4% sui token in uscita e al 10% sulla scrittura in cache: il totale è un limite inferiore. Sommando tutte le righe senza deduplica, i token letti dalla cache risultano circa 1,8 volte quelli veri.

I dati durano quanto le sessioni: Claude Code cancella quelle più vecchie di `cleanupPeriodDays`. Per confrontare periodi lontani, salva il CSV.

## metriche-task.py

Ricava le metriche per task (peso, tempi, lanci) dal blocco yaml dei file task e dalle sessioni di Claude Code, al posto delle righe di `metrics.md` scritte a mano. Sola lettura, tranne il CSV chiesto. Usa solo il Python di sistema e le funzioni di lettura di `consumi-agenti.py`, che deve stare nella stessa cartella.

### Uso

```sh
~/agents-workflow/claude/scripts/metriche-task.py <da> <a> [--progetto <nome>] [--csv <file>] [--sessioni <cartella>] [--progetti <cartella>]
```

- `<da>` e `<a>`: date `AAAA-MM-GG`, ora locale, estremi compresi.
- `--progetto`: il nome della cartella del progetto; un nome che non esiste è un errore.
- `--csv`: il dettaglio, una riga per task. Una cella vuota vuol dire non misurato. Il file deve finire in `.csv` e non può stare nella cartella delle sessioni; uno che esiste si sovrascrive solo se la sua prima riga è l'intestazione del CSV di questo script.
- `--sessioni` e `--progetti`: default `~/.claude/projects` e `~/projects`.

Su stdout: riepilogo per peso finale (ogni valore con il numero di casi `n`), lanci non attribuiti per agente e motivo, task non ritrovati, cosa non è misurato.

### Come conta

- Task: i file `features/<feature>/tasks/<id>-<nome>.md` (anche `features/<a>/<b>/tasks/`), escluse le cartelle `_template`, `_standards`, `_archivio` e `worktrees`. Il blocco yaml può essere recintato o in testa al file tra righe `---`. Peso iniziale `weight_assigned`, finale `weight`; rischi, tentativi e stato come sono scritti oggi.
- Lancio: un file di trascrizione di un subagente. Le riprese dello stesso agente restano un lancio.
- Esecutore: `backend`, `frontend`, `mobile`, `database`, `devops`, `documentation`, `design`, e `test` o `security` in modalità `task`. Controllo: `reviewer`, e `test` o `security` in modalità `check` o `review`. Gli altri agenti non sono contati.
- La modalità si legge nei primi 1500 caratteri del prompt: «modalità check», «Mode: check», «mode `review`», «`check` mode». Un lancio di `test` o `security` che non la indica non si indovina: va nella colonna `lanci_senza_modalita`, fuori dai minuti di esecutore e di controlli, e conta solo per la fine.
- Inizio: primo lancio di un esecutore. Fine: ultima attività di un lancio attribuito. I minuti da inizio a fine sono di orologio.
- Minuti di esecutore e di controlli: unione dei tratti di attività (lanci paralleli contati una volta), senza le attese di un messaggio e i silenzi oltre 15 minuti.
- Un task sta nel periodo secondo il giorno del suo inizio; senza lanci di esecutore, del primo lancio; senza lanci, secondo `started_at`, ed è elencato come non ritrovato.
- Un subagente con file di sessione di forma inattesa o illeggibile è scartato e contato nell'uscita.

### Attribuzione

Vale il prompt di lancio (il primo messaggio del subagente).

1. Citazioni riconosciute: il percorso `features/<feature>/tasks/<id>-…`; `tasks/<id>-…` con la feature nominata prima (o l'unica nominata); «il file che inizia con <id>» vicino a `tasks`; «task <id> della feature <feature>».
2. Conta come il riferimento è introdotto. «Task:», «il tuo task è», «task attuale» indicano il task del lancio. «vedi», «fonti», «contesto», «modello», «precedente», «dipende da», «dipendenze», «leggi prima», «schema di», «come nel», «same pattern as» lo presentano come riferimento, insieme ai file elencati con lui. Un task citato solo come riferimento non riceve il lancio, anche se è l'unico.
3. Se un solo task è indicato come quello del lancio, vale lui. Altrimenti, tolti i riferimenti, vale il primo; se veniva dopo un riferimento e ne restano più d'uno, il lancio è `ambiguo`. Due o più task chiesti insieme («A e B», «A and B», un elenco, «due task») non si attribuiscono.
4. Senza nessuna citazione di file vale il ramo `task/<feature>/<id>`, se nel prompt ce n'è uno solo.
5. La modalità `feature_end` riguarda la feature, non un task.
6. Il progetto viene dal percorso; se manca, è quello che ha quella feature con quell'id; con feature omonime decidono il prompt e la cartella di lavoro, altrimenti è `ambiguo`.

Nel dubbio il lancio resta fuori. Il nome di un worktree, la descrizione del lancio e un «task 031» senza feature non bastano.

### Limiti

- Un lancio che presenta il proprio task con «Contesto:», «leggi prima» e simili, senza «Task:», resta fuori.
- Un task che ha solo lanci di `test` o `security` senza modalità non ha inizio né minuti di esecutore e di controlli.
- Un task fatto per intero dal coordinatore non ha lanci: risulta non ritrovato. Il lavoro della sessione principale non è misurato.
- I task chiesti insieme perdono quei lanci, quindi i loro controlli risultano più bassi.
- Un agente ripreso per lavorare su un altro task resta sul primo.
- Una correzione o una diagnosi successiva che cita il task ne sposta la fine, anche di giorni.
- Le sessioni cancellate (`cleanupPeriodDays`) non lasciano tracce: per confrontare periodi lontani, salva il CSV.

### Taratura (2026-12-22)

| Cosa | Campione | Confronto | Esito (misurato) |
|---|---|---|---|
| inizio, fine e lanci per task | 26 task di due progetti, a caso (seme 20261222) tra quelli avviati dall'8 al 22 dicembre | `jq` sulle chiamate `Agent` delle sessioni principali, per percorso completo del file | 23 uguali entro 1 minuto. 2 con inizio diverso di quasi 5 minuti: la sessione principale registra la chiamata di un agente lanciato da uno script quando finisce, lo script usa il primo messaggio dell'agente. 1 con 4 lanci in più: citano il task con «il file che inizia con», che il confronto non cerca |
| attribuzione | lanci dall'8 al 21 dicembre | numero del task nella descrizione del lancio, che lo script non legge | uguali in 925 lanci su 925 che hanno un numero |
| attribuzione | 45 lanci attribuiti, di cui 30 con più task citati e 3 per ramo | rilettura del prompt | 0 sbagliati nel campione. Una revisione indipendente ha poi trovato fuori dal campione un lancio dato a un task citato solo come riferimento e 4 lanci con la modalità non letta: corretti |
| solo come riferimento | tutti i 3 lanci di tutto lo storico | rilettura del prompt | 1 giusto, 1 difendibile, 1 sbagliato: la preparazione di una prova manuale introdotta da «Contesto:» |
| senza modalità | tutto lo storico | conteggio dello script | 5 lanci, nessuno tra quelli attribuiti a task dall'8 al 21 dicembre |
| non attribuiti | 77 lanci di `backend`, `frontend`, `reviewer`, `test` e `security` non attribuiti prima delle correzioni (3 di questi oggi risultano `feature_end`) | rilettura dell'inizio del prompt | 5 riconducibili a un task solo da nome del worktree, cartella di lavoro temporanea o descrizione; gli altri sono lavori senza task, diagnosi o più task insieme |
| minuti per task | tutti i 335 task ritrovati | un secondo codice, scritto a parte | prima delle correzioni del 2026-12-22: 319 uguali entro 0,1 minuti; dei 16 diversi, 6 erano limiti del codice di confronto |
| task ritrovati | 343 task dall'8 al 21 dicembre | file dei task non ritrovati | 335 ritrovati (97,7%); degli 8 mancanti, 7 risultano dal file fatti dal coordinatore |
