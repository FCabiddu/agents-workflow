# Formato delle decisioni di progetto

Una decisione di progetto (ADR) è una scelta tecnica che vale per tutto il progetto, non solo per la feature in cui è nata. Per esempio: «le date si salvano in UTC», «i form si validano con Zod nelle Server Action», «niente librerie di stato globale».

Le decisioni stanno in `~/projects/<progetto>/decisioni/`, un file per decisione: `ADR-<NNNN>-<nome-breve>.md`, con numeri progressivi. `decisioni/index.md` elenca le decisioni con il loro stato: gli agenti leggono l'indice e aprono solo le decisioni che riguardano il loro lavoro.

## Regole

- Nasce solo da una decisione presa e accettata: una decisione del design, di un suo emendamento o una decisione imprevista dell'esecuzione con `Portata: progetto`, di una feature accettata; la scelta dello stack di un progetto nuovo; una scelta tecnica che l'utente detta per tutto il progetto. Una feature `da buttare` non ne genera.
- La scrive il main agent all'unione in `develop`, copiando la decisione dal documento in cui è nata. Non è un nuovo documento da contestare.
- Non si riscrive e non si cancella. Quando una feature accettata la cambia, nasce una decisione nuova con `Supera: ADR-<NNNN>`, e la vecchia passa a `superata da ADR-<NNNN>`.
- Un design che va contro una decisione `accettata` deve dirlo con `Supera:` e il motivo. Altrimenti è un'obiezione `blocker`. Anche una scelta dettata dall'utente può superare una decisione: su XS e S è l'unica strada senza passare dall'architect.
- Prima di copiare una decisione, il main agent controlla l'indice: se una decisione `accettata` nata dopo il design riguarda lo stesso tema, per esempio da una feature in parallelo, chiede all'utente quale vale prima dell'unione, e l'altra diventa `superata da`.
- Al più 30 righe. Il racconto resta nella feature: qui solo la regola e il perché.
- Nei task e nelle revisioni si cita come regola, con il suo ID (`ADR-0007`), nell'elenco `standards`.

## Rapporto con gli altri documenti

- Una decisione `accettata` prevale sulle "Convenzioni del repository" di `project.md`. Quando ne contraddice una, il main agent sposta quella convenzione in "Debito tecnico" con il rimando all'ID.
- Lo stack, con versioni e comandi, sta solo in "Stack e comandi" di `project.md`. `ADR-0001` contiene il perché della scelta e rimanda a `docs/stack-choice.md`.
- Una scelta tecnica dettata dall'utente va solo in `decisioni/`. "Regole dell'utente" resta per ok, divieti e regole di lavoro.

## File della decisione

````markdown
# ADR-<NNNN>: <titolo, scritto come regola>

```yaml
id: ADR-<NNNN>
stato: accettata          # oppure: superata da ADR-<NNNN>
data: AAAA-MM-GG          # data dell'accettazione
origine: <feature, docs/stack-choice.md oppure «utente, AAAA-MM-GG»>
supera: []                # ID delle decisioni che sostituisce
```

## Contesto
Il problema, in due o tre frasi.

## Decisione
La regola da seguire, in forma imperativa.

## Alternative scartate
Ognuna con il motivo.

## Conseguenze
Cosa diventa più facile, cosa costa, cosa va fatto ogni volta.
````

## Indice

````markdown
# Decisioni di progetto

| ID | Titolo | Stato | Data |
|---|---|---|---|
| ADR-0001 | Stack: Next 16, Postgres, Vercel | accettata | 2026-11-10 |
````
