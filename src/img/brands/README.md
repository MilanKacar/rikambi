# Logotipi marki vozila

Ovdje stavite logotipe marki vozila. Generator (`build.py`) ih automatski
pronalazi i prikazuje na naslovnoj strani i na stranici `/marke/`.

## Kako dodati logo

1. Nazovite datoteku **po slug-u marke** (mala slova, bez razmaka):

| Marka          | Ime datoteke            |
|----------------|-------------------------|
| Volkswagen     | `volkswagen.svg`        |
| Audi           | `audi.svg`              |
| Škoda          | `skoda.svg`             |
| Seat           | `seat.svg`              |
| Opel           | `opel.svg`              |
| Renault        | `renault.svg`           |
| Dacia          | `dacia.svg`             |
| Peugeot        | `peugeot.svg`           |
| Citroën        | `citroen.svg`           |
| Ford           | `ford.svg`              |
| Fiat           | `fiat.svg`              |
| Alfa Romeo     | `alfa-romeo.svg`        |
| Lancia         | `lancia.svg`            |
| Mercedes-Benz  | `mercedes-benz.svg`     |
| BMW            | `bmw.svg`               |
| Toyota         | `toyota.svg`            |
| Honda          | `honda.svg`             |
| Nissan         | `nissan.svg`            |
| Mazda          | `mazda.svg`             |
| Hyundai        | `hyundai.svg`           |
| Kia            | `kia.svg`               |
| Suzuki         | `suzuki.svg`            |
| Volvo          | `volvo.svg`             |
| Mini           | `mini.svg`              |

2. Podrzani formati: `.svg` (najbolje), `.png`, `.webp`, `.jpg`.
3. Pokrenite `python3 build.py` ponovo.

## Ako logo ne postoji

Umjesto slike prikazuje se stilizovani krug sa nazivom marke (fallback), tako
da stranica uvijek izgleda dobro.

## Napomena o autorskim pravima

Logotipi proizvodjaca vozila su zasticeni znakovi. Koristite sluzbene (press
kit) verzije ili provjerite da imate pravo koristiti ih u svrhu prikaza
asortimana. Generator ne preuzima logotipe — vi ih dostavljate.
