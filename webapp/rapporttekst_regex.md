# Rapporttekst: Regex (kopiér ind i rapporten)

## Til kapitlet om kode (fx nyt afsnit 6.1.x "Regulære udtryk")

**6.1.x Regulære udtryk (regex)**
Når en alarm annulleres, gemmer alarmcentralen hvilket armbånd der stoppede den, som fx `"CANCEL:10"`.
I faldloggen bruger vi et regulært udtryk til at finde armbåndets nummer, så der står `"Armbånd 10"`:

```python
match = re.fullmatch(r"CANCEL:(\d+)", cancelled_by)
if match:
    cancelled_by = "Armbånd " + match.group(1)
```

**Teori:**
Et regulært udtryk er et mønster, der beskriver hvordan en tekst skal se ud. I Python bruges modulet `re`.

- `CANCEL:` skal stå præcis sådan.
- `\d` betyder ét ciffer (0-9), og `+` betyder "én eller flere", så `\d+` er et tal.
- `( )` gemmer den del af teksten, så den kan hentes med `match.group(1)`.
- `re.fullmatch` kræver, at hele teksten passer. Passer den ikke, fx `"CANCEL:abc"`, giver den `None`,
  og teksten vises uændret.

## Til kapitel 9 (nyt krav)

| | |
|---|---|
| **ID** | 23 (eller næste ledige nummer) |
| **Krav** | Faldloggen skal bruge et regulært udtryk til at vise hvilket armbånd der annullerede alarmen. |
| **Prioritet** | 3 |
| **Kategori** | Python |
| **Accepttest** | Der udløses et fald på værelse 101, og alarmen annulleres med armbånd 10. Derefter åbnes `/faldlog`. |
| | Testen vurderes som bestået, hvis kolonnen "Annulleret af" viser "Armbånd 10". |
| **Billede og link til video** | Screenshot af faldloggen |
