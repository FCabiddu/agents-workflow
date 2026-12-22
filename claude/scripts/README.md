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

Argomenti facoltativi per la riga di `metrics.md`: `--task`, `--peso-iniziale`, `--peso-finale`, `--rischi`, `--inizio`, `--fine`, `--tentativi`, `--controlli-min`. I valori mancanti restano come segnaposto, per esempio `<INIZIO?>`. `Data` è oggi, `Fine` l'ora della chiusura, `Feature` e `Task` vengono dal nome del ramo. La riga è l'ultima stampata:

```
| Data | Feature | Task | Peso iniziale | Peso finale | Rischi | Inizio | Fine | Tentativi | Controlli (min) |
```

### Esito della suite

Due righe, con il commit per intero:

```
commit: <40 caratteri>
exit: 0
```

**Passo obbligatorio: il lavoro dell'esecutore si committa sul ramo del task prima di lanciare la suite.** L'esito si salva quando si lancia la suite, nel worktree del task, e il commit si legge prima della suite:

```sh
cd <worktree del task>
git status --porcelain      # deve essere vuoto (link a node_modules a parte)
sha=$(git rev-parse HEAD)
<comando della suite completa>; code=$?
printf 'commit: %s\nexit: %s\n' "$sha" "$code" > <file-esito>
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
