"""Join official IPL auction shortlists to published sold results.

Uses pdftotext -layout. The negative label means not bought at the auction
(including shortlisted players not called), not an observed no-bid event.
"""
import argparse
import json
import re
import subprocess
from decimal import Decimal
from difflib import get_close_matches
from pathlib import Path
from urllib.request import urlopen

import unicodedata

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {year: f"https://www.iplt20.com/auction/{year}" for year in range(2023, 2027)}
EXPECTED_SALES = {2023:80, 2024:72, 2025:182, 2026:77}

def normalized(name):
    return "".join(c for c in unicodedata.normalize("NFKD", name).casefold() if c.isalnum())

PDF = {
    2023: "https://www.iplt20.com/cms/files/jot2qw8s50z1/i84JgHWTXB1sBKJnnYTJQ/ae2c10e65b6b601f4f065e0aed45deec/TATA_IPL_2023_Player_Auction_List.pdf",
    2024: "https://www.iplt20.com/cms/files/jot2qw8s50z1/4uWL0ZpUcDe51UAfaVq45m/44a89146cc35057b6e4cd1349761a012/IPL_2024_Auction_List_Nov_12.pdf",
    2025: "https://documents.iplt20.com/bcci/documents/1731674068078_TATA%20IPL%202025-%20Auction%20List%20-15.11.24.pdf",
    2026: "https://www.iplt20.com/cms/files/jot2qw8s50z1/6I7aEzrceYYpeUVi2qZm3/ce1814c9d6d5b2a8e112f45202804884/TATA-IPL-2026-Auction-List-8.12.25.pdf",
}
COUNTRIES = (
    "India", "England", "Australia", "New Zealand", "South Africa", "West Indies", "Sri Lanka",
    "Bangladesh", "Afghanistan", "Zimbabwe", "Ireland", "Scotland", "Netherlands", "Netherland", "Namibia",
    "USA", "Canada", "UAE", "United Arab Emirates", "Nepal", "Oman", "Italy", "Malaysia",
    "Singapore", "Kenya", "Hong Kong", "Papua New Guinea", "Pakistan",
)
TOTALS = {2023:405, 2024:333, 2025:574, 2026:369}
NOT_ON_PUBLISHED_SHORTLIST = {2023: {"Shivam Singh"}, 2025: {"Jofra Archer"}}
ROW = re.compile(r'^\s*(\d+)\s+(\d+)\s+([A-Z]+\d*)\s+(.*)')
COUNTRY = re.compile(r'\b('+'|'.join(sorted(COUNTRIES,key=len,reverse=True))+r')\s*(?:[A-Z]{2,6})?\s*$')
TAIL = re.compile(r'\d{2}/\d{2}/\d{4}\s+(\d{1,2})\s+(BATTER|BATSMAN|BOWLER|ALL.ROUNDER|WICKET.?KEEPER|KEEPER)', re.I)
PRICE = re.compile(r'\b(Capped|Uncapped|Associate)\s+(\d{2,3})\b',re.I)


def sold_list(html, year):
    for match in re.finditer(r"self\.__next_f\.push\((\[1,.*?\])\)</script>", html):
        payload = json.loads(match[1])[1]
        tag = re.search(r'"soldPlayers":\[', payload)
        if tag:
            rows, _ = json.JSONDecoder().raw_decode(payload[tag.end() - 1:])
            if len(rows) == EXPECTED_SALES[year] and all(x['status']=='sold' for x in rows):
                return rows
    raise ValueError(f"{year}: incomplete official sales")


def shortlist(text, year):
    out=[]
    for line in text.splitlines():
        m=ROW.match(line)
        if not m: continue
        i, set_no, group, detail=m.groups()
        t=TAIL.search(detail)
        c=COUNTRY.search(detail[:t.start()]) if t else None
        b=PRICE.search(detail)
        if not all((t,c,b)): raise ValueError(f"{year}:{i} could not parse {line}")
        full_name=" ".join(detail[:c.start()].split())
        country=c[1]
        age, position=t.groups()
        role=position.upper().replace("-","_").replace(" ","_")
        role={"BATSMAN":"BATTER","WICKET_KEEPER":"WICKETKEEPER","KEEPER":"WICKETKEEPER"}.get(role,role)
        out.append(dict(lot_number=int(i),set_number=int(set_no),set_code=group,full_name=full_name,
            nationality=country,age=int(age),primary_role=role,is_capped=b[1].casefold()=="capped",
            is_overseas=country!="India",base_price_lakhs=int(b[2]),sold_price_lakhs=None))
    if [r['lot_number'] for r in out]!=list(range(1,TOTALS[year]+1)):
        raise ValueError(f"{year}: expected {TOTALS[year]} consecutive lots; got {len(out)}")
    return out


def join(text, html, year):
    rows = shortlist(text, year)
    indexed={}
    for row in rows: indexed.setdefault(normalized(row["full_name"]), []).append(row)
    misses=[]
    for r in sold_list(html,year):
        key=normalized(r['displayName'])
        if key not in indexed:
            options=get_close_matches(key,indexed,n=4,cutoff=.45)
            misses.append((r['displayName'],[indexed[k][0]['full_name'] for k in options]))
            continue
        options=indexed[key]
        if len(options)>1:
            options=[x for x in options if x['primary_role']==r['role'].upper().replace('-','_') and x['base_price_lakhs']==round(r['basePrice']*100)]
        if len(options)!=1:
            misses.append((r['displayName'],indexed[key]));continue
        row=options[0]
        if row['sold_price_lakhs'] is not None: raise ValueError(f"Duplicate sale: {key}")
        row["sold_price_lakhs"]=int(Decimal(str(r['winningBid']))*100)
        row["winning_team"]=r['soldTeam']['shortName']
    return rows, misses


def load_outcomes(cache=None):
    outcomes={}
    for year,url in PDF.items():
        if cache:
            text=(cache/f'{year}.txt').read_text()
            html=(cache/f'{year}.html').read_text()
        else:
            with urlopen(url,timeout=45) as f:
                text=subprocess.check_output(["pdftotext","-layout","-","-"],input=f.read()).decode()
            with urlopen(SOURCES[year],timeout=45) as f: html=f.read().decode()
        rows,misses=join(text,html,year)
        allowed=NOT_ON_PUBLISHED_SHORTLIST.get(year,set())
        if {m[0] for m in misses} != allowed:
            raise ValueError(f"{year}: unexpected unmatched sales {misses}")
        if sum(r["sold_price_lakhs"] is not None for r in rows) != EXPECTED_SALES[year]-len(allowed):
            raise ValueError(f"{year}: incorrect positive count")
        outcomes[year]=rows
    return outcomes

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache",type=Path, help="Local 2023–2026 .txt and .html source files")
    args=parser.parse_args()
    print({year: len(rows) for year, rows in load_outcomes(args.cache).items()})

if __name__=="__main__":
    main()
