# Cibo che si compone seguendo lo scroll

fonte: screen recording di un reel Instagram sponsorizzato (luccas2santos, "A page can also tell a story"), 23 novembre 2026. Quattro siti di ristoranti mostrati su un portatile: un kebab ("Premium", CHARRED TO PERFECTION), un ristorante di pesce ("The Current", THE SEA MEETS THE SAUCE), un hamburger ("All Star Burgers", SMASHED TO ORDER) e una piadina ripiena ("Premium", FRESH FROM FIRE, WRAPPED WITH LOVE). Autori dei siti non indicati.
realizzato: no

In tutti i siti il piatto è l'oggetto centrale della pagina e si trasforma mentre si scorre: gli ingredienti arrivano, il piatto si monta o si apre, e i testi delle sezioni cambiano accanto. Il messaggio del video è «il movimento segue lo scroll».

## Effetti

| Effetto | Come si realizza | Costo stimato |
|---|---|---|
| Spiedino che si posa sulla piadina, la salsa che cola e la piadina che si chiude attorno (kebab) | Sequenza di fotogrammi o video renderizzati, disegnati su `<canvas>` in base allo scroll, come per ORYZO | Medio con i fotogrammi pronti, alto se vanno generati o renderizzati |
| Lo stesso spiedino che passa da una sezione all'altra, cambiando scala e posizione, mentre lo sfondo passa da scuro a crema (kebab) | Immagine scontornata fissata con ScrollTrigger e animata in `scale`, `rotate` e posizione; cambio di sfondo come in `soluzioni/cambio-tema-scroll.md` | Basso-medio |
| Fiamme che salgono sotto la carne in una sezione (kebab) | Video in loop con canale alfa (WebM) o sequenza di fotogrammi, sopra o sotto l'immagine del piatto | Medio |
| Forchettata di spaghetti che si avvolge a spirale con frutti di mare che fluttuano attorno e poi ricade nel piatto (The Current) | Sequenza di fotogrammi legata allo scroll; in alternativa livelli scontornati separati (pasta, cozze, gamberi) con parallasse diverso | Medio |
| Hamburger, patatine e frullato che compaiono uno dopo l'altro e finiscono nella scatola da asporto (All Star Burgers) | Livelli scontornati che entrano in sequenza con ScrollTrigger; la scatola come ultimo fotogramma o immagine sovrapposta | Basso-medio |
| Piadina che si gonfia, si piega e si riempie di ingredienti che volano dentro, fino al rotolo chiuso (Premium, piadina) | Sequenza di fotogrammi; gli ingredienti in volo possono essere livelli separati per dare profondità | Medio-alto |
| Titoli serif o condensati grandi accanto al piatto, che cambiano a ogni sezione con numero di sezione | Testo HTML con dissolvenza o `testo-blur-reveal`, sezioni pinned con ScrollTrigger | Basso |

## Da tenere presente

- Il codice è la parte facile: tutto dipende dai fotogrammi del piatto. Servono foto o render del cliente, oppure immagini o video generati, ritagliati e ripuliti, con luce e angolo coerenti tra un fotogramma e l'altro.
- Con le foto vere del cliente la versione economica è a livelli scontornati con parallasse, senza la trasformazione continua del piatto.
- Una sequenza di 100-150 fotogrammi pesa vari MB: servono WebP o AVIF, caricamento progressivo e una versione con meno fotogrammi su mobile.
- Con `prefers-reduced-motion` resta il fotogramma finale di ogni sezione, con i testi in dissolvenza.
- I testi restano HTML vero, non disegnati nel canvas.
