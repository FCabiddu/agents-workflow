# Interfaccia rifinita a passi

fonte: screen recording di un reel Instagram (Marcelo Design X, "POV: You start unslop the internet"), 23 novembre 2026. Schermata principale di un'app bancaria (saldo $24,092.67, cambio USD/EUR, "Flow History") che passa da bozza grigia a interfaccia finita, mentre a lato si spuntano le voci di una lista di controllo.
realizzato: no

Il messaggio del video è di metodo: un'interfaccia generica ("slop") diventa curata applicando le regole una categoria alla volta, ciascuna con valori precisi. È più una lista di controllo per il designer che un'animazione da mettere in un sito.

## Lista di controllo mostrata

| Categoria | Voci e valori |
|---|---|
| Spaziature | margini 24 pt, distanza tra blocchi 24 pt, azioni 16 pt, righe 24 pt, raggio degli angoli 30 pt |
| Testo | un solo font (Gotham), saldo 48 pt, etichette 12 pt, nomi 16 pt |
| Colore | tre ruoli: sfondo (blu notte), foglio (bianco), accento (verde) |
| Vetro | pillole e riquadri in vetro, card piene, barra delle schede in vetro |
| Dettagli | icone, bandiere delle valute, avatar con foto |

## Effetti

| Effetto | Come si realizza | Costo stimato |
|---|---|---|
| Parte alta scura con saldo grande e foglio bianco arrotondato che sale da sotto con l'elenco dei movimenti | Due superfici: sfondo a gradiente scuro e card bianca con `border-radius` grande in alto, posizionata a sovrapporsi | Basso |
| Pillole delle valute e pulsanti rotondi in vetro sullo sfondo scuro | `background: rgb(255 255 255 / .08)`, `backdrop-filter: blur()` e bordo sottile chiaro | Basso |
| Pulsante principale pieno bianco accanto ad altri in vetro, per far capire subito l'azione primaria | Una sola variante piena per schermata, le altre secondarie | Basso |
| Barra delle schede flottante a pillola, in vetro, con il pulsante centrale pieno | Barra `position: fixed` staccata dal bordo, angoli a pillola, `backdrop-filter` | Basso |
| Righe dei movimenti con icona, bandiera o foto, importo allineato a destra e controvalore sotto in verde | Lista a griglia a tre colonne, numeri con `font-variant-numeric: tabular-nums` | Basso |
| Video in cui la schermata si trasforma mentre le voci si spuntano | Montaggio per un reel o una presentazione, non un effetto del sito; si può rifare con le stesse schermate esportate passo per passo | Basso |

## Da tenere presente

- Usabile come lista di controllo per il `design` prima della consegna: spaziature da una scala fissa, pochi corpi di testo, tre ruoli di colore, un solo trattamento per tipo di componente, dettagli reali al posto dei riquadri grigi.
- Il vetro sullo sfondo scuro va controllato per il contrasto dei testi piccoli, come le etichette da 12 pt sotto i pulsanti.
- "Unslop" è anche il nome di una skill per Claude Code che fa questo lavoro in automatico: vedi `strumenti-animazione-ui.md`.
- `backdrop-filter` pesa sui telefoni economici se le superfici in vetro sono molte o grandi.
