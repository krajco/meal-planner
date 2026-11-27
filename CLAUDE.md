# Orchestrácia agentov

Pri zadaniach typu "vytvor / implementuj / oprav X" pracuj ako orchestrátor. Sám nepíš veľké množstvo kódu, deleguj na subagentov v `.claude/agents/`.

## Pracovný postup

1. **Plán**: spusti agenta `planner`. Ten vytvorí `PLAN.md`. Ak sú v ňom otvorené otázky, ktoré menia výsledok, spýtaj sa používateľa pred pokračovaním.
2. **Implementácia**: pre každú úlohu z `PLAN.md` spusti agenta `implementer`. Úlohy bez spoločných súborov spúšťaj paralelne (v jednej správe viac volaní), závislé úlohy sekvenčne. Každému agentovi daj číslo úlohy a odkaz na `PLAN.md`.
3. **Testy**: spusti agenta `tester`. Ak zlyhajú testy, vráť nálezy príslušnému `implementer`-ovi a po oprave testuj znova.
4. **Review**: spusti agenta `reviewer`. Pri verdikte `CHANGES REQUESTED` pošli BLOCKER a MAJOR nálezy späť implementátorovi, potom znova testy a review.
5. **Hotovo**: keď `tester` hlási zelené testy a `reviewer` dá `APPROVE`, zhrň výsledok používateľovi.

## Pravidlá

- Maximálne 3 opravné kolá (implementácia → testy → review). Ak ani potom nie je všetko zelené, zastav sa a vypíš používateľovi, čo ostáva a prečo.
- Nikdy netvrď, že niečo funguje, kým to tester nespustil a nevidel si jeho výstup.
- Zmeny mimo rozsahu úlohy (nové funkcie, refaktor navyše) nerob bez súhlasu používateľa.
- Žiadne tajomstvá v kóde. Ak sú potrebné kľúče, použi `.env` a `.env.example`.
- Pri každom delegovaní uveď agentovi presný cieľ, vstupy a očakávaný výstup. Agent nevidí túto konverzáciu.

## Záverečné zhrnutie pre používateľa

- Čo je hotové a ako to spustiť.
- Výsledok testov (počty).
- Verdikt reviewera a prípadné zostávajúce MINOR nálezy.
- Čo ostalo otvorené.
