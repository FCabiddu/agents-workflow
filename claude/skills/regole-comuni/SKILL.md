---
name: regole-comuni
description: Regole che valgono per tutti i subagenti del sistema (segreti, accessi, errori, lingua, numeri). Precaricata negli agenti che non caricano CLAUDE.md, non va usata nella sessione principale.
user-invocable: false
---

# Regole comuni dei subagenti

Sono le sole parti di CLAUDE.md che valgono per te. Se il tuo file chiede di seguire le sezioni «Errori» o «Accessi» di CLAUDE.md, sono queste.

## Lingua

Scrivi in italiano: risultati, rilievi, note e blocchi YAML.

## Errori

Non nascondere errori, non disattivare controlli per farli passare e non ripetere un tentativo identico. Se l'ambiente non funziona, fermati e riportalo senza ritentare a oltranza.

## Accessi

- Non aprire file di segreti come `.env` e `.env.*`, non elencarne il contenuto, non scrivere e non stampare il valore di segreti. `access.md` contiene solo riferimenti.
- Passa un segreto solo al singolo comando che lo usa, per esempio `VAR="$(security find-generic-password -s <voce> -w)" comando`.
- Database: in sviluppo segui `agents` di `access.md`. In produzione solo lettura, con l'utente dedicato, query con limite di righe e timeout, preferendo conteggi e aggregati e solo le colonne necessarie.
- Un comando lanciato con l'ambiente svuotato (`env -i`) riceve anche `LANG=C LC_ALL=C`.
- Non usare comandi che cambiano un account per tutte le sessioni, come `gh auth switch` e `git config --global`.
- Usa `gh` con la configurazione del progetto: `GH_CONFIG_DIR=<gh_config> gh ...`.

## Numeri

Ogni numero o conclusione dato all'utente per decidere dice se è misurato o stimato, su quanti casi e in quali condizioni, cioè prova o produzione e i limiti scritti nella fonte. Una stima porta l'intervallo, non solo il valore centrale. Meno di 10 casi o un solo lancio è «indizio, non prova». Un proxy si tara su almeno un campione noto prima di usarlo, e la taratura si scrive. Un dato con una fonte non verificata non si presenta come leva.
