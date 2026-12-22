# Nuovo progetto

Si legge quando l'utente conferma che il progetto è nuovo (`CLAUDE.md`, «Progetto attivo»). Vale per il main agent.

1. Copia `~/projects/_template/` in `~/projects/<nome>/` e compila `repository` dai remote.
2. Chiedi all'utente `commit`, `branching`, aree e controlli. Proponi una prima "Strategia di test": confini da sostituire e cammini base del prodotto. Chiedi i riferimenti per `access.md`, mai i valori dei segreti.
3. Se il repository è vuoto o contiene solo file come README e licenza, prima scegliete lo stack:
   - chiedi all'utente cosa deve fare il progetto e quali vincoli ha, come hosting, budget, tecnologie già usate e richieste del cliente;
   - lancia `architect` in modalità `stack_choice`, poi `challenger` in modalità `stack_choice`;
   - mostra opzioni e obiezioni all'utente e fagli scegliere;
   - salva opzioni, obiezioni e scelta in `~/projects/<nome>/docs/stack-choice.md`;
   - scrivi la scelta come prima decisione di progetto, `decisioni/ADR-0001-stack.md`, secondo `~/projects/_standards/formats/decisione.md`, e aggiungila a `decisioni/index.md`.

   Poi lancia `architect` in modalità `project_setup`, passando lo stack scelto se c'è, e `challenger` in modalità `project_setup`. Scrivi le obiezioni in `~/projects/<nome>/challenges.md`, mostra proposta e obiezioni all'utente e scrivi `project.md` solo dopo il suo ok.
4. Il remote deve usare `git_host` e l'email git del repository deve essere `git_email`, impostata con `git config --local user.email`. Con `commit: agent` lo fai tu, con `commit: user` indichi i comandi all'utente.
5. Se per lo stack non c'è un profilo approvato in `~/projects/_standards/stacks/`, proponi `architect` in modalità `stack_profile`, poi lancia `challenger` in modalità `stack_profile`. Dopo l'ok dell'utente, metti il profilo `status: approved` e aggiungilo a `stack_profiles`.
