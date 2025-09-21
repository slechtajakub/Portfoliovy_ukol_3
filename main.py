"""
main.py: třetí projekt do Engeto Online Python Akademie

author: Jakub Šlechta
email: slechtajakub.97@gmail.com
"""

import sys
import csv
import re
from typing import List, Dict, Tuple
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

# --- Validace vstupu ---
VOLBY_DOMAIN = ("www.volby.cz", "volby.cz")
VALID_PATH_PREFIX = "/pls/ps2017nss/ps32"
BASE_HEADERS = ["kód obce", "název obce", "voliči v seznamu", "vydané obálky", "platné hlasy"]


# -------------------- Pomocné utility --------------------

def die(msg: str) -> None:
    """Vypíše chybu a ukončí program s nenulovým kódem."""
    print(f"Chyba: {msg}", file=sys.stderr)
    sys.exit(1)


def clean_text(s: str) -> str:
    """Normalizuje whitespace."""
    return re.sub(r"\s+", " ", s or "").strip()


def parse_int(txt: str) -> int:
    """Převede číslo z formátu volby.cz (NBSP, mezery, tečky) na int. Procenta ignoruje."""
    if txt is None:
        return 0
    raw = txt
    t = (raw.replace("\xa0", " ")
             .replace(" ", "")
             .replace(".", "")
             .strip())
    if ("," in raw) or ("%" in raw):  # chráníme se proti procentům
        return 0
    return int(t) if t.isdigit() else 0


# -------------------- Validace a stažení HTML --------------------

def validate_args(argv: List[str]) -> Tuple[str, str]:
    """Vrátí (url, out_csv) a ověří počet argů, správnou URL a příponu .csv."""
    if len(argv) != 3:
        die("Program se spouští se 2 argumenty:\n"
            "1) URL územního celku (ps32 z volby.cz)\n"
            "2) Název výstupního CSV souboru (např. vysledky_prostejov.csv)")
    url = argv[1].strip()
    out_csv = argv[2].strip()

    if not out_csv.lower().endswith(".csv"):
        die("Druhý argument musí být název .csv souboru.")

    parsed = urlparse(url)
    if parsed.netloc.lower() not in VOLBY_DOMAIN or not parsed.path.startswith(VALID_PATH_PREFIX):
        die("První argument musí být URL z domény volby.cz na stránku ps32 (územní celek).")

    return url, out_csv


def fetch_html(url: str) -> BeautifulSoup:
    """
    Stáhne HTML a vrátí BeautifulSoup.
    DŮLEŽITÉ: předáváme BYTES (r.content), aby si BeautifulSoup sám zvolil správné kódování
    podle <meta charset>. Tím se vyhneme „mojibake“ (rozbité diakritice).
    """
    try:
        r = requests.get(url, timeout=20)
        r.raise_for_status()
        soup = BeautifulSoup(r.content, "html.parser")  # necháme BS detekovat kódování
        if not getattr(soup, "original_encoding", None):
            # nouzový fallback, kdyby se kódování nepodařilo detekovat
            enc = r.apparent_encoding or "utf-8"
            soup = BeautifulSoup(r.content.decode(enc, errors="replace"), "html.parser")
        return soup
    except requests.RequestException as e:
        die(f"Chyba při stahování '{url}': {e}")


# -------------------- Seznam obcí z ps32 --------------------

def get_municipalities(soup: BeautifulSoup) -> List[Tuple[str, str, str]]:
    """
    Vrátí [(kód, název, detail_url), ...] pro všechny obce na stránce ps32.
    Kód obce je v <td class="cislo"> s <a>, název ve vedlejším <td>.
    Filtrujeme pouze odkazy vedoucí na detail obce (ps311 / xobec=).
    """
    municipalities = []
    for td in soup.find_all("td", class_="cislo"):
        a = td.find("a", href=True)
        if not a:
            continue
        code = clean_text(a.get_text())
        href = a["href"]

        # relativní → absolutní URL
        if href.startswith("/"):
            detail_url = f"https://www.volby.cz{href}"
        else:
            detail_url = f"https://www.volby.cz/pls/ps2017nss/{href}"

        # název obce je ve vedlejším <td>
        name_td = td.find_next_sibling("td")
        name = clean_text(name_td.get_text()) if name_td else ""

        if ("ps311" in detail_url) or ("xobec=" in detail_url):
            municipalities.append((code, name, detail_url))

    # unikáty a řazení podle kódu (číselně)
    uniq = {}
    for k, n, u in municipalities:
        uniq[(k, n)] = u
    try:
        sorted_keys = sorted(uniq.keys(), key=lambda x: int(x[0]))
    except ValueError:
        sorted_keys = list(uniq.keys())
    return [(k, n, uniq[(k, n)]) for (k, n) in sorted_keys]


# -------------------- Detail obce (ps311) --------------------

def extract_overview_stats(soup: BeautifulSoup) -> Dict[str, int]:
    """
    Vrátí {voters, envelopes, valid} pro danou obec.
    1) primárně hledá podle headers='sa2'/'sa3'/'sa6'
    2) fallback: podle textových popisků
    """
    def _by_header(h: str) -> int:
        td = soup.find("td", headers=h)
        return parse_int(td.get_text()) if td else 0

    voters = _by_header("sa2")
    envelopes = _by_header("sa3")
    valid = _by_header("sa6")

    if voters or envelopes or valid:
        return {"voters": voters, "envelopes": envelopes, "valid": valid}

    # Fallback – hledání podle popisků
    labels = {
        "voliči v seznamu": "voters",
        "vydané obálky": "envelopes",
        "platné hlasy": "valid",
    }
    out = {v: 0 for v in labels.values()}
    for cell in soup.find_all(["td", "th"]):
        key = clean_text(cell.get_text()).lower()
        if key in labels:
            val_td = cell.find_next("td")
            if val_td:
                out[labels[key]] = parse_int(val_td.get_text())
    return out


def extract_parties_votes(soup: BeautifulSoup) -> Dict[str, int]:
    """
    Vrátí {název_strany: počet_hlasů}. Bere POČTY (t*sb3), ne procenta.
    Využívá strukturu dvou sloupců (div.t2_470) – páruje názvy a počty přes 'headers'.
    """
    parties: Dict[str, int] = {}

    # dvě tabulky vedle sebe (t1_..., t2_...)
    for idx, tb in enumerate(soup.find_all("div", class_="t2_470"), start=1):
        # názvy: headers="t{idx}sa1 t{idx}sb2"
        name_cells = tb.find_all("td", headers=re.compile(fr"t{idx}sa1 t{idx}sb2"))
        # počty: headers="t{idx}sa2 t{idx}sb3"
        vote_cells = tb.find_all("td", headers=re.compile(fr"t{idx}sa2 t{idx}sb3"))

        for nc, vc in zip(name_cells, vote_cells):
            name = clean_text(nc.get_text())
            if not name or name == "-":
                continue
            votes = parse_int(vc.get_text())
            parties[name] = votes

    # fallback, kdyby se struktura lišila
    if not parties:
        for tr in soup.find_all("tr"):
            name_cell = tr.find("td", class_="overflow_name")
            name = clean_text(name_cell.get_text()) if name_cell else ""
            if not name or name.lower() == "název strany":
                continue
            votes = None
            for td in reversed(tr.find_all("td")):
                txt = clean_text(td.get_text())
                stripped = (txt.replace("\xa0", " ").replace(" ", "").replace(".", "").strip())
                if stripped.isdigit() and ("," not in txt) and ("%" not in txt):
                    votes = int(stripped); break
            if votes is not None:
                parties[name] = votes

    return parties


def get_party_order(detail_urls: List[str]) -> List[str]:
    """Vrátí pořadí sloupců stran – podle první použitelné obce (zachová nalezené pořadí)."""
    for url in detail_urls:
        s = fetch_html(url)
        p = extract_parties_votes(s)
        if p:
            return list(p.keys())   # dict v Py3.7+ zachovává pořadí vložení
    return []


# -------------------- Hl. část: stáhni a ulož --------------------

def scrape_region(region_url: str) -> List[Dict[str, str]]:
    region = fetch_html(region_url)
    municipalities = get_municipalities(region)
    if not municipalities:
        die("Na zadané stránce se nepodařilo najít seznam obcí (čekám stránku ps32).")

    detail_urls = [u for _, _, u in municipalities]
    party_order = get_party_order(detail_urls)
    if not party_order:
        die("Nepodařilo se zjistit seznam stran z detailu obce.")

    rows: List[Dict[str, str]] = []

    for code, name, detail_url in municipalities:
        soup = fetch_html(detail_url)
        stats = extract_overview_stats(soup)
        votes = extract_parties_votes(soup)

        # tichá náprava, když by 'platné' bylo 0, ale ze stran víme součet
        valid_calc = sum(votes.get(p, 0) for p in party_order)
        valid_final = stats.get("valid", 0) or valid_calc

        row: Dict[str, str] = {
            "kód obce": code,
            "název obce": name,
            "voliči v seznamu": str(stats.get("voters", 0)),
            "vydané obálky": str(stats.get("envelopes", 0)),
            "platné hlasy": str(valid_final),
        }
        for party in party_order:
            row[party] = str(votes.get(party, 0))
        rows.append(row)

    return rows


def save_csv(rows: List[Dict[str, str]], path: str) -> None:
    """Uloží výsledky do CSV (UTF-8 s BOM kvůli Excelu na Windows)."""
    if not rows:
        die("Nemám co uložit (žádné řádky).")
    headers = list(rows[0].keys())
    try:
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=headers)
            w.writeheader()
            w.writerows(rows)
    except OSError as e:
        die(f"Chyba při zápisu CSV '{path}': {e}")


def main() -> None:
    # lepší výstup diakritiky v PowerShellu
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    region_url, out_csv = validate_args(sys.argv)
    print(f"Stahuji data z: {region_url}")
    rows = scrape_region(region_url)
    save_csv(rows, out_csv)
    print(f"Hotovo! Uloženo do: {out_csv} ({len(rows)} obcí)")


if __name__ == "__main__":
    main()
