# Strumenti per animazioni e interfacce

fonte: screen recording di un reel Instagram (Riccardo Belli Contarini, classifica di cinque strumenti), 23 novembre 2026. Siti mostrati: motion.dev, animejs.com, bklit.com, kokonutui.com, github.com/heydamir/unslop. Versioni, licenze e prezzi non verificati.
realizzato: no

Il catalogo oggi usa GSAP con ScrollTrigger e SplitText, Lenis e React Three Fiber (vedi `codice/README.md`). Questi strumenti sono alternative o aggiunte da valutare quando un progetto le richiede, non sostituti decisi.

## Strumenti

| Posizione | Strumento | Cosa fa | Quando valutarlo |
|---|---|---|---|
| 5 | Motion (motion.dev, ex Framer Motion) | Libreria di animazioni per React, JavaScript e Vue: animazioni a molle, gesti, layout e scroll. Offre una skill e un server MCP per gli agenti | Animazioni di interfaccia in React (aperture, liste, cambi di layout), dove GSAP è più pesante del necessario |
| 4 | Anime.js | Motore di animazione JavaScript leggero: timeline, stagger su griglie, molle, elementi trascinabili, strumenti SVG (morph di forme, tratti disegnati, percorsi) | Animazioni SVG e sequenze a griglia fuori da React o senza GSAP |
| 3 | Bklit UI | Grafici React animati pronti da copiare: aree, ciambelle, barre, funnel, radar, heatmap, con interazioni al passaggio del mouse | Dashboard e pagine con dati, dove servono grafici curati senza disegnarli da zero |
| 2 | Kokonut UI | Componenti React aperti per app e interfacce AI, più componenti interattivi giocosi: lampada da tirare, liquido che si inclina trascinando, manopola della temperatura, cursore "scorri per confermare" | Componenti di app AI e microinterazioni da cui partire |
| 1 | Unslop | Skill per Claude Code e altri agenti che trova i segni di un'interfaccia fatta con l'AI (gradienti viola, bagliori, etichette con emoji, testi vuoti, spaziature incerte) e la ridisegna con una direzione decisa dal prodotto | Revisione di un'interfaccia prima della consegna; vedi anche `interfaccia-rifinita-a-passi.md`, dallo stesso tema "unslop" |

## Da tenere presente

- Aggiungere una libreria di animazione accanto a GSAP in uno stesso progetto raddoppia peso e modi di fare la stessa cosa: se ne sceglie una per progetto.
- Bklit e Kokonut si copiano nel progetto come codice: va controllata la licenza e il codice diventa nostro da mantenere.
- Unslop si installa come plugin di Claude Code: è una modifica al sistema di lavoro e richiede l'ok dell'utente. Il suo controllo si sovrappone in parte alla revisione del `design`.
