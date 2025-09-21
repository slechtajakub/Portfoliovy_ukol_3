# ELECTION SCRAPER (volby PSP 2017)
Třetí portfoliový projekt ENGETO PYTHON ACADEMY


---


## 1) Popis projektu

Tento projekt slouží k **extrahování výsledků z parlamentních voleb v roce 2017 (PSP ČR)**.
Skript stáhne data pro vybraný okres/územní celek z webu volby.cz a uloží je do CSV souboru.

- Zdrojové stránky: **[https://www.volby.cz/pls/ps2017nss/ps3?xjazyk=CZ](https://www.volby.cz/pls/ps2017nss/ps3?xjazyk=CZ)**

**Výstupní CSV obsahuje sloupce:**

- kód obce,
- název obce,
- voliči v seznamu,
- vydané obálky,
- platné hlasy, 
- a jeden sloupec pro každou kandidující stranu s počtem hlasů (ne procenta).

## 2) Instalace knihoven

Knihovny použité v kódu jsou uvedené v souboru **`requirements.txt`**.

Doporučuji použít **nové virtuální prostředí**.

**Ověření a instalace knihoven**
```bash
pip3 --version                    # ověřím verzi správce balíčků (pip)
pip3 install -r requirements.txt  # nainstalujeme knihovny ze souboru
```

**Vytvoření a použití virtuálního prostředí**

```
Windows (PowerShell):

py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip3 install -r requirements.txt
```

```
macOS / Linux:

python3 -m venv .venv
source .venv/bin/activate
pip3 install -r requirements.txt
```

## 3) Spuštění projektu

Spuštění souboru **`main.py`** v rámci příkazového řádku požaduje **dva** povinné argumenty:

URL stránky typu ps32 (konkrétní okres/územní celek) z volby.cz
- př: https://www.volby.cz/pls/ps2017nss/ps32?xjazyk=CZ&xkraj=12&xnumnuts=7103

Název výstupního souboru, který musí končit .csv
- př: vysledky_prostejov.csv


Po úspěšném zahájení se vám stáhnou výsledky jako soubor s příponou **`.csv`** do stejné složky, odkud skript spouštíte.

- **Pozor v PowerShellu (Windows): URL dejte do uvozovek – obsahuje znak &.**

## 4) Ukázka projektu
**Výsledky hlasování pro okres Prostějov**

    1. argument (URL):
        https://www.volby.cz/pls/ps2017nss/ps32?xjazyk=CZ&xkraj=12&xnumnuts=7103

    2. argument (název CSV):
        vysledky_prostejov.csv

**Spuštění programu:**

```
Windows(PowerShell) :

python .\main.py "https://www.volby.cz/pls/ps2017nss/ps32?xjazyk=CZ&xkraj=12&xnumnuts=7103" "vysledky_prostejov.csv"
```


**Průběh stahování:**
```
Stahuji data z: https://www.volby.cz/pls/ps2017nss/ps32?xjazyk=CZ&xkraj=12&xnumnuts=7103
Hotovo! Uloženo do: vysledky_prostejov.csv (97 obcí)
```


**Částečný výstup (ukázka CSV):**
```
kód obce,název obce,voliči v seznamu,vydané obálky,platné hlasy,Občanská demokratická strana,ANO 2011,Česká pirátská strana,...
589201,Prostějov,35673,20514,20288,3283,6514,1796,...
589210,Mostkovice,1302,783,772,152,236,58,...
589231,Klenovice na Hané,1124,678,666,142,214,56,...
```