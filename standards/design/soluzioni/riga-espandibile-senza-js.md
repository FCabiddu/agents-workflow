# Riga espandibile senza JavaScript

tipo: componente
costo: basso
materiali: nessuno
progetti: sleeplessgm, dashboard dei costi (feature `dashboard-costi`, accettata il 2026-12-08); cartella locale `~/Desktop/sleeplessgm-dashboard-costi`, senza remote
librerie: nessuna (HTML e CSS)

## Cosa fa
In una tabella, un clic su qualsiasi punto di una riga apre sotto di lei un riquadro con i dettagli, in coppie etichetta-valore. Un secondo clic lo richiude. Funziona anche con la tastiera (Invio e Spazio).

## Quando usarla
Per tabelle di sola lettura con molte colonne, dove le righe devono restare su una riga sola e il resto sta nel dettaglio. Non per pagine che devono funzionare su browser vecchi (serve `:has`) e non per righe con collegamenti nelle celle: sotto la copertura del clic non si possono cliccare.

## Dove si trova il codice
- `sleeplessgm-dashboard-costi/src/pagine/layout.ts`: `rigaEspandibile` (un `<tbody>` con riga dei dati e riga di dettaglio, `<details><summary aria-controls>` nella prima cella) e `coppieDettaglio` (la griglia del dettaglio)
- `sleeplessgm-dashboard-costi/static/stile.css`: sezione «Riga espandibile senza JavaScript» (`tr.dati` con `position: relative`, `::after` del `summary` che copre la riga, `tbody:has(details[open]) .dettaglio`)

## Mobile e animazioni ridotte
Nessuna animazione, quindi niente da ridurre. Provata solo su desktop a 1280 px (Chromium e WebKit); su schermi piccoli non è stata provata.

## Prestazioni
Nessuno script. Con 50 righe per pagina le righe dei dati restano alte uguali (41,8 px in Chromium e WebKit).

## Problemi incontrati
- Serve `:has`: Safari 15.4, Chrome 105, Firefox 121. Senza, il dettaglio non si apre.
- La copertura del clic non deve finire sopra il menu laterale: la tabella ha `position: relative` e il menu un `z-index` più alto.
- Alternative scartate: ricarica con `?aperta=` (una lettura dei dati a ogni clic), `:target` (non si chiude con lo stesso gesto), casella di controllo con `:has` (annunciata come casella e non come pulsante).
- L'id della riga lega `aria-controls` al dettaglio: solo lettere, cifre e trattini, mai un id del database.
