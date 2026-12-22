# Verifica dell'utente

Si legge quando l'utente dà l'esito di una verifica: `accettato`, `da correggere` o `da buttare`. Vale per il main agent. La lista dei passi sta anche in `CLAUDE.md`, «Verifica dell'utente»; qui ci sono i dettagli.

## Con `accettato`

1. **Unione.** Prima dell'unione restano i controlli di remote ed email, e dopo l'unione il controllo dei tipi e le guardie di `project.md`. L'unione si fa nella cartella dove `develop` è attivo. Se ha conflitti, l'esecutore corregge solo i file in conflitto, senza comandi git. Tu chiudi l'unione e rilanci i test di quei file, poi la suite completa. Con `commit: user` indichi i comandi all'utente.
2. **Ok concessi.** Nelle "Regole dell'utente" di `project.md`, gli ok della feature che concedevano qualcosa, come lanci, scritture o comandi, passano in `regole-archivio.md` del progetto; i divieti e le chiusure della feature, come «niente altri lanci a pagamento», restano.
3. **Decisioni.** Copia in `decisioni/` del progetto le decisioni con `Portata: progetto` del design, dei suoi emendamenti e quelle impreviste registrate in `challenges.md`, secondo `~/projects/_standards/formats/decisione.md`: un file per decisione, la riga in `index.md` e, per ogni `Supera:`, lo stato `superata da` sulla decisione vecchia. Prima controlla i conflitti con le decisioni nate dopo il design e, se una decisione contraddice una convenzione di `project.md`, sposta la convenzione in "Debito tecnico", come indica il formato.
4. **Scheda di design.** Se `design` o `frontend` hanno segnalato in `notes` una soluzione di design nuova o modificata, scrivi o aggiorna la sua scheda in `~/projects/_standards/design/soluzioni/` secondo `_format.md` e la riga in `index.md`.
5. **Feature chiuse.** Nel `status.md` del progetto la feature accettata resta in una riga sola, in "Feature chiuse", con data e commit.

## Con `da correggere`

- Se la correzione va nella stessa direzione, resti nella feature senza un nuovo triage né `challenger`: crei il task di correzione con la differenza rispetto alla richiesta e le decisioni in `challenges.md` restano valide.
- Se cambia direzione, fai un triage leggero sulla sola differenza e un giro di `challenger` in modalità `triage`. Nella riga del peso elenchi quali decisioni restano e quali sono superate, poi rifai le fasi i cui documenti la correzione invalida.
