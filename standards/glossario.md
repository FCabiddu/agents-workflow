# Glossario del sistema

Una parola, un solo significato. Vale per le istruzioni del sistema: `CLAUDE.md`, agenti, skill e `_standards`. Per i termini della tabella non si usano le parole della terza colonna. Un termine nuovo che serve in più file del sistema si aggiunge qui prima di usarlo.

| Termine | Significato | Non usare al suo posto |
|---|---|---|
| richiesta | Ciò che l'utente chiede di fare. Una richiesta di lavoro passa dal triage | ticket, issue |
| feature | Il lavoro nato da una richiesta, con la sua cartella `features/<nome>/` | epic |
| task | Una parte di una feature, assegnata a un solo esecutore, con il suo file in `tasks/` | ticket, attività |
| peso | La dimensione del lavoro: XS, S, M, L. Decide il percorso | taglia |
| rischio | Quanto può costare un errore: login, pagamenti, dati personali, migrazioni, segreti. Aggiunge controlli | criticità |
| area | La parte tecnica che un esecutore copre, tra le `areas` di `project.md` | dominio |
| percorso | La sequenza di fasi che il peso impone | flusso, pipeline |
| fase | Un tratto del percorso: analisi, esecuzione, verifica | step |
| passo | Una voce dei "Prossimi passi" di `status.md`, da seguire in ordine | todo |
| esecutore | L'agente che scrive il codice o i file di un'area | sviluppatore |
| controlli automatici | I comandi di test, lint, controllo dei tipi e guardie indicati in `project.md`, lanciati dal main agent | CI |
| controlli | I giudizi su una modifica elencati in `checks`: `security` e `test`, che sono agenti, e `privacy`, `accessibility`, `performance`, `seo`, che sono skill del `reviewer`. Il `reviewer` stesso è un controllo del percorso | — |
| controlli prima di un comando | Le letture che precedono un comando soggetto a ok o un push: DB attivo, servizi spenti, remote ed email | precondizioni |
| test | Da solo indica i test del codice. L'agente si scrive `test`, con il codice | — |
| verifica dell'utente | Il momento in cui l'utente prova una feature e dà l'esito | collaudo, review |
| esito della verifica | Uno tra `accettato`, `da correggere`, `da buttare` | stato, giudizio |
| esito | Da solo indica il risultato di un comando o di un controllo | — |
| ok | Il consenso esplicito dell'utente a un tipo di azione, con i suoi limiti | approvazione, via libera |
| regola | Un vincolo con ID da rispettare nel codice, nell'elenco `standards` di un task: `Q-` di `quality.md`, profilo di stack, controlli, `ADR-`. "Regole dell'utente" e "regola del progetto" sono nomi propri delle sezioni di `project.md` | linea guida |
| divieto | Ciò che un agente non deve fare in un progetto, scritto in "Divieti" | restrizione |
| convenzione | Un uso già presente nel codice del progetto, ricavato da un file e scritto in `project.md` | — |
| criterio | Un criterio di accettazione `AC-` della spec, verificabile | condizione |
| decisione | Una scelta presa da un agente o dall'utente, scritta con il suo motivo | — |
| decisione del design | Una decisione `D-` di `design.md`, con alternative, compromesso e portata | — |
| decisione di progetto | Una decisione che vale per tutto il progetto, salvata in `decisioni/` come `ADR-` | — |
| portata | Se una decisione vale solo per la feature (`feature`) o per tutto il progetto (`progetto`) | — |
| obiezione | Un problema sollevato dal challenger, con gravità, evidenza e alternativa | critica |
| giro | Un passaggio del challenger su un documento, con le risposte dell'autore | iterazione, round |
| emendamento | Un file a parte che cambia solo alcune decisioni del design durante l'esecuzione | — |
| lancio a pagamento | Un'esecuzione che chiama AI o servizi a pagamento | run |
| prova a vuoto | Il percorso vero di un lancio fino al primo punto di spesa, senza spendere | dry run, simulazione |
| budget | La spesa massima per AI e servizi a pagamento che l'utente concede a una feature, scritta in `project.md`. Il limite di tempo per peso si chiama budget di tempo | — |
| tetto | La spesa massima per lancio che l'utente scrive in `project.md`. Nel codice è il numero massimo di chiamate di un lancio o di uno scenario | — |
| mandato di autonomia | L'ok esplicito dell'utente a lavorare senza fermarsi su feature nominate | delega |
| produzione | L'ambiente usato dagli utenti reali, con i loro dati | live, prod |
| difetto accettato | Un problema noto che l'utente decide di tenere, registrato come tradeoff | bug noto |
| cammino base | Un uso del prodotto che deve funzionare sempre, qualunque feature cambi, per esempio «creo un personaggio e la prima scena parte». Elencato nella "Strategia di test" di `project.md` con il test che lo copre | percorso base, flusso, happy path |
| invariante | Una regola che vale per tutto il prodotto e non per una sola feature, per esempio «un testo già visibile al giocatore non fa scattare il filtro». Elencata nella "Strategia di test" con il test che la verifica | proprietà generale |
| meccanismo | Il controllo o il pezzo di codice da cui nasce un errore, indicato con il file o la funzione, non con un nome libero | componente |
| strategia di test | La sezione di `project.md` che dice cosa si sostituisce nei test, quali sono i cammini base e le invarianti, con i loro test e i segnali di produzione | test plan |
