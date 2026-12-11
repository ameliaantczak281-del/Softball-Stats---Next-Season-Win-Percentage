#!/usr/bin/env python3
"""Build a CSV of 2023 Division I softball stats and 2024 overall win rates.

Requires Python 3.10+, lxml, pypdf, and curl. Run with --help for options.
The team list is the 2023 final RPI cohort (including transition teams);
it is used for identity only. Stats come from official athletics sites.
Rates are decimal fractions. ISO uses SLG and AVG to three decimal places.
WHIP uses outs recorded, and a tie is half a win for 2024 win percentage.
Pitching IP uses softball notation (for example, 10.2 means 10 2/3 innings).

Install: python3 -m pip install lxml pypdf
Run: python3 softball_scraper.py --output d1_softball_2023_2024.csv
Team index: https://www.warrennolan.com/softball/2023/rpi-live
"""

import argparse
import base64
import gzip
import csv
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from urllib.parse import unquote, urljoin

from lxml import html
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
COHORT = """
Abilene Christian acusports.com
Akron gozips.com
Alabama rolltide.com
Alabama A&M aamusports.com
Alabama State bamastatesports.com
Albany ualbanysports.com
Alcorn State alcornsports.com
Appalachian State appstatesports.com
Arizona arizonawildcats.com
Arizona State thesundevils.com
Arkansas arkansasrazorbacks.com
Arkansas-Pine Bluff uapblionsroar.com
Army goarmywestpoint.com
Auburn auburntigers.com
Austin Peay letsgopeay.com
BYU byucougars.com
Ball State ballstatesports.com
Baylor baylorbears.com
Bellarmine athletics.bellarmine.edu
Belmont belmontbruins.com
Bethune-Cookman bcuathletics.com
Binghamton bubearcats.com
Boise State broncosports.com
Boston College bceagles.com
Boston University goterriers.com
Bowling Green bgsufalcons.com
Bradley bradleybraves.com
Brown brownbears.com
Bryant bryantbulldogs.com
Bucknell bucknellbison.com
Buffalo ubbulls.com
Butler butlersports.com
Cal Poly gopoly.com
Cal State Bakersfield gorunners.com
Cal State Fullerton fullertontitans.com
Cal State Northridge gomatadors.com
California calbears.com
California Baptist cbulancers.com
Campbell gocamels.com
Canisius gogriffs.com
Central Arkansas ucasports.com
Central Connecticut ccsubluedevils.com
Central Michigan cmuchippewas.com
Charleston cofcsports.com
Charleston Southern csusports.com
Charlotte charlotte49ers.com
Chattanooga gomocs.com
Clemson clemsontigers.com
Cleveland State csuvikings.com
Coastal Carolina goccusports.com
Colgate colgateathletics.com
Colorado State csurams.com
Columbia gocolumbialions.com
Connecticut uconnhuskies.com
Coppin State coppinstatesports.com
Cornell cornellbigred.com
Creighton gocreighton.com
Dartmouth dartmouthsports.com
Dayton daytonflyers.com
DePaul depaulbluedemons.com
Delaware bluehens.com
Delaware State dsuhornets.com
Detroit detroittitans.com
Drake godrakebulldogs.com
Drexel drexeldragons.com
Duke goduke.com
East Carolina ecupirates.com
East Tennessee State etsubucs.com
Eastern Illinois eiupanthers.com
Eastern Kentucky ekusports.com
Elon elonphoenix.com
Evansville gopurpleaces.com
FAU fausports.com
FGCU fgcuathletics.com
FIU fiusports.com
Fairfield fairfieldstags.com
Fairleigh Dickinson fduknights.com
Florida floridagators.com
Florida A&M famuathletics.com
Florida State seminoles.com
Fordham fordhamsports.com
Fresno State gobulldogs.com
Furman furmanpaladins.com
Gardner-Webb gwusports.com
George Mason gomason.com
George Washington gwsports.com
Georgetown guhoyas.com
Georgia georgiadogs.com
Georgia Southern gseagles.com
Georgia State georgiastatesports.com
Georgia Tech ramblinwreck.com
Grambling State gsutigers.com
Grand Canyon gculopes.com
Green Bay greenbayphoenix.com
Hampton hamptonpirates.com
Hartford hartfordhawks.com
Harvard gocrimson.com
Hawaii hawaiiathletics.com
Hofstra gohofstra.com
Holy Cross goholycross.com
Houston uhcougars.com
Houston Christian hcuhuskies.com
Howard hubison.com
IUPUI iupuijags.com
Idaho State isubengals.com
Illinois fightingillini.com
Illinois State goredbirds.com
Incarnate Word uiwcardinals.com
Indiana iuhoosiers.com
Indiana State gosycamores.com
Iona ionagaels.com
Iowa hawkeyesports.com
Iowa State cyclones.com
Jackson State gojsutigers.com
Jacksonville judolphins.com
Jacksonville State jaxstatesports.com
James Madison jmusports.com
Kansas kuathletics.com
Kennesaw State ksuowls.com
Kent State kentstatesports.com
Kentucky ukathletics.com
LSU lsusports.net
Lafayette goleopards.com
Lamar lamarcardinals.com
Lehigh lehighsports.com
Liberty libertyflames.com
Lindenwood lindenwoodlions.com
Lipscomb lipscombsports.com
Long Beach State longbeachstate.com
Long Island liuathletics.com
Longwood longwoodlancers.com
Louisiana ragincajuns.com
Louisiana Tech latechsports.com
Louisville gocards.com
Loyola-Chicago loyolaramblers.com
Loyola-Marymount lmulions.com
Maine goblackbears.com
Manhattan gojaspers.com
Marist goredfoxes.com
Marshall herdzone.com
Maryland umterps.com
Maryland Eastern Shore umeshawksports.com
McNeese mcneesesports.com
Memphis gotigersgo.com
Mercer mercerbears.com
Merrimack merrimackathletics.com
Miami (OH) miamiredhawks.com
Michigan mgoblue.com
Michigan State msuspartans.com
Middle Tennessee goblueraiders.com
Minnesota gophersports.com
Mississippi State hailstate.com
Mississippi Valley State mvsusports.com
Missouri mutigers.com
Missouri State missouristatebears.com
Monmouth monmouthhawks.com
Montana gogriz.com
Morehead State msueagles.com
Morgan State morganstatebears.com
Mount Saint Mary's mountathletics.com
Murray State goracers.com
Nebraska huskers.com
Nevada nevadawolfpack.com
New Mexico golobos.com
New Mexico State nmstatesports.com
Niagara purpleeagles.com
Nicholls geauxcolonels.com
Norfolk State nsuspartans.com
North Alabama roarlions.com
North Carolina goheels.com
North Carolina A&T ncataggies.com
North Carolina Central nccueaglepride.com
North Carolina State gopack.com
North Dakota fightinghawks.com
North Dakota State gobison.com
North Florida unfospreys.com
North Texas meangreensports.com
Northern Colorado uncbears.com
Northern Illinois niuhuskies.com
Northern Iowa unipanthers.com
Northern Kentucky nkunorse.com
Northwestern nusports.com
Northwestern State nsudemons.com
Notre Dame fightingirish.com
Oakland goldengrizzlies.com
Ohio ohiobobcats.com
Ohio State ohiostatebuckeyes.com
Oklahoma soonersports.com
Oklahoma State okstate.com
Ole Miss olemisssports.com
Omaha omavs.com
Oregon goducks.com
Oregon State osubeavers.com
Pacific pacifictigers.com
Penn pennathletics.com
Penn State gopsusports.com
Pittsburgh pittsburghpanthers.com
Portland State goviks.com
Prairie View A&M pvpanthers.com
Presbyterian College gobluehose.com
Princeton goprincetontigers.com
Providence friars.com
Purdue purduesports.com
Purdue Fort Wayne gomastodons.com
Queens queensathletics.com
Quinnipiac gobobcats.com
Radford radfordathletics.com
Rhode Island gorhody.com
Rider gobroncs.com
Robert Morris rmucolonials.com
Rutgers scarletknights.com
SIUE siuecougars.com
Sacramento State hornetsports.com
Sacred Heart sacredheartpioneers.com
Saint Bonaventure gobonnies.com
Saint Francis (PA) sfuathletics.com
Saint John's redstormsports.com
Saint Joseph's sjuhawks.com
Saint Louis slubillikens.com
Saint Mary's College smcgaels.com
Saint Peter's saintpeterspeacocks.com
Saint Thomas tommiesports.com
Sam Houston State gobearkats.com
Samford samfordsports.com
San Diego usdtoreros.com
San Diego State goaztecs.com
San Jose State sjsuspartans.com
Santa Clara santaclarabroncos.com
Seattle University goseattleu.com
Seton Hall shupirates.com
Siena sienasaints.com
South Alabama usajaguars.com
South Carolina gamecocksonline.com
South Carolina State scsuathletics.com
South Carolina Upstate upstatespartans.com
South Dakota goyotes.com
South Dakota State gojacks.com
South Florida gousfbulls.com
Southeast Missouri semoredhawks.com
Southeastern Louisiana lionsports.net
Southern gojagsports.com
Southern Illinois siusalukis.com
Southern Indiana usiscreamingeagles.com
Southern Miss southernmiss.com
Southern Utah suutbirds.com
Stanford gostanford.com
Stephen F. Austin sfajacks.com
Stetson gohatters.com
Stonehill stonehillskyhawks.com
Stony Brook stonybrookathletics.com
Syracuse cuse.com
Tarleton State tarletonsports.com
Tennessee utsports.com
Tennessee State tsutigers.com
Tennessee Tech ttusports.com
Tennessee-Martin utmsports.com
Texas texassports.com
Texas A&M 12thman.com
Texas A&M-Commerce lionathletics.com
Texas A&M-Corpus Christi goislanders.com
Texas Southern tsusports.com
Texas State txst.com
Texas Tech texastech.com
Toledo utrockets.com
Towson towsontigers.com
Troy troytrojans.com
Tulsa tulsahurricane.com
UAB uabsports.com
UC Davis ucdavisaggies.com
UC Riverside gohighlanders.com
UC San Diego ucsdtritons.com
UC Santa Barbara ucsbgauchos.com
UCF ucfknights.com
UCLA uclabruins.com
UIC uicflames.com
ULM ulmwarhawks.com
UMBC umbcretrievers.com
UMKC kcroos.com
UMass umassathletics.com
UMass-Lowell goriverhawks.com
UNCG uncgspartans.com
UNCW uncwsports.com
UNLV unlvrebels.com
UTA utamavs.com
UTEP utepminers.com
UTSA goutsa.com
Utah utahutes.com
Utah State utahstateaggies.com
Utah Tech utahtechtrailblazers.com
Utah Valley gouvu.com
Valparaiso valpoathletics.com
Villanova villanova.com
Virginia virginiasports.com
Virginia Tech hokiesports.com
Wagner wagnerathletics.com
Washington gohuskies.com
Weber State weberstatesports.com
Western Carolina catamountsports.com
Western Illinois goleathernecks.com
Western Kentucky wkusports.com
Western Michigan wmubroncos.com
Wichita State goshockers.com
Winthrop winthropeagles.com
Wisconsin uwbadgers.com
Yale yalebulldogs.com
Youngstown State ysusports.com
"""
SOURCE_OVERRIDES = {'Arkansas': {'schedule': ['https://arkansasrazorbacks.com/stats/softball/2024/teamcume.htm'],
              'stats': ['https://arkansasrazorbacks.com/stats/softball/2023/teamcume.htm']},
 'Auburn': {'stats': ['https://auburntigers.com/sports/softball/stats/season/2023']},
 'BYU': {'schedule': ['https://byucougars.com/sports/softball/schedule/season/2024'],
         'stats': ['https://byucougars.com/sports/softball/stats/season/2023']},
 'Bradley': {'schedule': ['https://bradleybraves.com/sports/softball/schedule/2024?grid=true']},
 'Central Connecticut': {'schedule': ['https://web.archive.org/web/20250108122744id_/https://ccsubluedevils.com/sports/sball/2023-24/schedule']},
 'Clemson': {'schedule': ['https://data.clemsontigers.com/Stats/Softball/2024/teamcume.htm'],
             'stats': ['https://data.clemsontigers.com/Stats/Softball/2023/teamcume.htm']},
 'George Mason': {'schedule': ['https://gomason.com/sports/softball/schedule/2024?grid=true']},
 'Georgia Tech': {'schedule': ['https://ramblinwreck.com/sports/w-softbl/schedule/season/2023-24'],
                  'stats': ['https://ramblinwreck.com/sports/w-softbl/stats/season/2022-23']},
 'Harvard': {'stats': ['https://s3.us-east-2.amazonaws.com/sidearm.nextgen.sites/gocrimson.com/stats/softball/2023/pdf/cume.pdf']},
 'Iowa': {'schedule': ['https://hawkeyesports.com/sports/softball/schedule/season/2023-24/'],
          'stats': ['https://hawkeyesports.com/sports/softball/stats/season/2022-23/']},
 'Kansas': {'stats': ['https://kuathletics.com/sports/2024/5/16/softball-archives']},
 'Kentucky': {'schedule': ['https://ukathletics.com/sports/softball/schedule/season/2024/'],
              'stats': ['https://storage.googleapis.com/ukathletics-com/2023/05/a9725257-sb_stats_052023.pdf']},
 'LSU': {'schedule': ['https://lsusports.net/sports/sb/schedule/season/2024/'],
         'stats': ['https://static.lsusports.net/assets/docs/sb/23stats/teamcume.htm']},
 'Nebraska': {'schedule': ['https://huskers.com/sports/softball/schedule/season/2024'],
              'stats': ['https://static.huskers.com/Softball/2023/teamcume.htm']},
 'New Mexico': {'schedule': ['https://golobos.com/sports/softball/schedule/season/2023-24/'],
                'stats': ['https://golobos.com/sports/softball/stats/season/2022-23']},
 'Notre Dame': {'schedule': ['https://fightingirish.com/sports/softball/schedule/season/2324'],
                'stats': ['https://fightingirish.com/sports/softball/stats/season/2223',
                          'https://fightingirish.com/sports/softball/stats/season/2022-23']},
 'Penn State': {'stats': ['https://gopsusports.com/sports/softball/stats/season/2023']},
 'Purdue Fort Wayne': {'schedule': ['https://gomastodons.com/sports/softball/schedule/2024?print=true',
                                    'https://gomastodons.com/sports/2014/4/30/softball-history']},
 'San Diego State': {'stats': ['https://goaztecs.com/sports/softball/stats/season/2023']},
 'San Jose State': {'schedule': ['https://sjsuspartans.com/sports/softball/schedule/season/2024'],
                    'stats': ['https://sjsuspartans.com/sports/softball/stats/season/2023']},
 'South Carolina': {'schedule': ['https://gamecocksonline.com/sports/softball/schedule/season/2024',
                                 'https://gamecocksonline.com/sports/softball/schedule/season/2024/'],
                    'stats': ['https://gamecocksonline.com/sports/softball/stats/season/2023']},
 'Stanford': {'stats': ['https://gostanford.com/sports/softball/stats/season/2023']},
 'Tennessee Tech': {'schedule': ['https://ttusports.com/sports/softball/schedule/2023-24']},
 'UCF': {'schedule': ['https://ucfknights.com/sports/softball/schedule/season/2024'],
         'stats': ['https://ucfknights.com/sports/softball/stats/season/2023']},
 'UTSA': {'schedule': ['https://goutsa.com/sports/softball/schedule/season/2024/'],
          'stats': ['https://goutsa.com/sports/softball/stats/season/2023']},
 'Utah State': {'schedule': ['https://utahstateaggies.com/sports/softball/schedule/2024?grid=true']},
 'Virginia': {'schedule': ['https://virginiasports.com/sports/softball/schedule/season/2023-24'],
              'stats': ['https://static.virginiasports.com/custompages/sports/w-softbl/stats/2022-2023/teamcume.htm',
                        'https://static.virginiasports.com/custompages/sports/w-softbl/stats/2022-2023/SeasonStats.pdf']},
 'Virginia Tech': {'stats': ['https://hokiesports.com/sports/softball/stats/season/2023']}}
RECORD_HISTORY_URLS = {"https://gomastodons.com/sports/2014/4/30/softball-history"}
NO_2024_D1 = {
    "Hartford": ("https://hartfordhawks.com/news/2024/1/30/softball-announces-2024-schedule.aspx",
                 "2024 was Hartford’s first full Division III season"),
}
# Transcribed team totals from the linked official team record books. These
# supplement the live scraper for archived reports without HTML tables.
ARCHIVED_STATS = {
    "East Tennessee State": (
        "https://dbukjj6eu5tsf.cloudfront.net/sidearm.sites/etsu.sidearmsports.com/documents/2024/7/25/SB_Record_Book_July_2024.pdf#page=7",
        {"avg": ".253", "slg": ".338", "ob": ".316"},
        {"ip": "349.0", "h": "398", "bb": "203", "so": "227"},
        {"fld": ".967"},
    ),
    "Kansas": (
        "https://kuathletics.com/documents/download/2024/4/10/Kansas-Softball-Record-Book.pdf#page=8",
        {"avg": ".243", "h": "312", "2b": "57", "3b": "10", "hr": "34", "bb": "137", "ab": "1281", "hbp": "18", "sf": "11"},
        {"ip": "326.1", "h": "353", "bb": "160", "so": "210"},
        {"fld": ".959"},
    ),
    "Kentucky": (
        "https://storage.googleapis.com/ukathletics-com/2023/05/a9725257-sb_stats_052023.pdf#page=1",
        {"avg": ".298", "slg": ".443", "ob": ".382"},
        {"ip": "338.1", "h": "349", "bb": "174", "so": "305"},
        {"fld": ".971"},
    ),
    "South Carolina": (
        "https://storage.googleapis.com/gamecocksonline-com/2024/02/ab030a88-2024-sb-record-book.pdf#page=29",
        {"avg": ".255", "slg": ".408", "ob": ".366"},
        {"ip": "395.2", "h": "329", "bb": "170", "so": "383"},
        {"fld": ".978"},
    ),
}
SUPPLEMENTAL_STATS = {
    "Kansas": (
        "https://kuathletics.com/sports/softball/schedule/2023",
        "OBP calculated from the 52 official game box scores",
    ),
    "Kentucky": (
        "https://s3.us-east-2.amazonaws.com/sidearm.nextgen.sites/utsports.com/documents/2024/2/2/2024_Softball_Record_Book.pdf?timestamp=20240202042313#page=12",
        "OBP, SLG and fielding percentage from Tennessee athletics’ season review",
    ),
}
ARCHIVED_RECORDS = {
    "Harvard": (
        "https://gocrimson.com/news/2025/2/27/softball-travels-to-chapel-hill-for-2025-mizuno-showdown.aspx",
        (30, 18, 0),
    ),
    "Notre Dame": (
        "https://fightingirish.com/news/2024/04/28/irish-fall-in-series-finale-with-boston-college",
        (26, 22, 0),
    ),
}

FIELDS = (
    "team", "obp_2023", "iso_2023", "whip_2023", "so_bb_2023",
    "fielding_pct_2023", "win_pct_2024", "avg_2023", "slg_2023",
    "pitching_ip_2023", "pitching_hits_allowed_2023", "pitching_bb_2023",
    "pitching_so_2023", "wins_2024", "losses_2024", "ties_2024",
    "stats_2023_url", "supplemental_2023_url", "record_2024_url", "notes",
)


def fetch(url, cache, timeout, refresh=False):
    key = hashlib.sha256(url.encode()).hexdigest()
    body = cache / (key + ".html")
    meta = cache / (key + ".json")
    if body.exists() and meta.exists() and not refresh:
        info = json.loads(meta.read_text())
        if info["status"] == 200:
            return info, body

    temporary = cache / (key + ".part")
    result = subprocess.run(
        ["curl", "-LsS", "--max-time", str(timeout), "--connect-timeout", "8",
         "--compressed", "--proto", "=https,http", "--proto-redir", "=https,http",
         "-w", "%{http_code} %{url_effective}", "-o", str(temporary), url],
        capture_output=True, text=True, check=False,
    )
    status, _, final = result.stdout.partition(" ")
    info = {"status": int(status or 0), "final": final, "url": url}
    if result.returncode:
        info["error"] = result.stderr.strip()
        temporary.unlink(missing_ok=True)
    elif temporary.exists():
        temporary.replace(body)
    meta.write_text(json.dumps(info))
    return info, body


def clean(text):
    return " ".join(text.split())


def norm(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def columns(row):
    return [clean(" ".join(cell.itertext())) for cell in row.xpath("./th|./td")]


def num(value):
    if value is None:
        return None
    value = value.replace(",", "").strip()
    if not re.fullmatch(r"(?:\d+(?:\.\d+)?|\.\d+)", value):
        return None
    return Decimal(value)


def ip_to_outs(value):
    if value is None:
        return None
    match = re.fullmatch(r"(\d+)(?:\.([012]))?", value)
    if match:
        return 3 * int(match[1]) + int(match[2] or "0")
    return None


def as_rate(value, places=3):
    return f"{value:.{places}f}" if value is not None else ""


def team_table_totals(tables):
    batting, pitching, fielding = {}, {}, {}
    summaries = {}
    for table in tables:
        section = ""
        header = None
        for row in table.xpath(".//tr"):
            cells = columns(row)
            if not cells:
                continue
            keys = [norm(cell) for cell in cells]
            if len(cells) == 1 and keys[0] in {"batting", "pitching", "fielding"}:
                section = keys[0]
                continue
            if section and len(cells) >= 2:
                if num(cells[1]) is not None:
                    summaries.setdefault((section, keys[0]), cells[1])
            if len(keys) >= 5 and (
                {"avg", "ab"} <= set(keys) or {"era", "ip"} <= set(keys)
                or {"po", "a", "e"} <= set(keys)
            ):
                header = keys
                continue
            if not header or not set(keys[:3]) & {"team", "total", "totals", "teamtotals", "overall"}:
                continue
            # Some older templates omit the jersey-number column on totals rows.
            if header[0] in {"", "no"} and keys[0] in {"total", "totals", "teamtotals", "overall"}:
                cells = [""] + cells
            values = dict(zip(header, cells))
            if {"avg", "ab"} <= values.keys() and not batting and num(values["ab"]):
                batting = values
            if {"era", "ip"} <= values.keys() and not pitching and ip_to_outs(values["ip"]):
                pitching = values
            if {"po", "a", "e"} <= values.keys() and not fielding and num(values["po"]):
                fielding = values
    return batting, pitching, fielding, summaries


def one(values, *labels):
    return next((values[key] for key in labels if num(values.get(key)) is not None), None)


def stats_values(batting, pitching, fielding, summary):
    def summary_value(group, label):
        return summary.get((group, label))

    avg = num(one(batting, "avg") or summary_value("batting", "battingaverage"))
    slg = num(one(batting, "slg", "slgpct") or summary_value("batting", "slugging"))
    if slg is None:
        hits, doubles, triples, homers, at_bats = [num(batting.get(key)) for key in ("h", "2b", "3b", "hr", "ab")]
        if None not in (hits, doubles, triples, homers, at_bats) and at_bats:
            slg = Decimal(as_rate((hits + doubles + 2 * triples + 3 * homers) / at_bats))
    obp = num(one(batting, "ob", "obp", "obpct") or summary_value("batting", "onbase"))
    if obp is None:
        hits, walks, hbp, ab, sf = [num(batting.get(key)) for key in ("h", "bb", "hbp", "ab", "sf")]
        if None not in (hits, walks, hbp, ab, sf) and ab + walks + hbp + sf:
            obp = (hits + walks + hbp) / (ab + walks + hbp + sf)
    field = num(one(fielding, "fld", "fldpct", "fpct") or summary_value("fielding", "fielding"))
    if field is None:
        po, assists, errors = [num(fielding.get(key)) for key in ("po", "a", "e")]
        if None not in (po, assists, errors) and po + assists + errors:
            field = (po + assists) / (po + assists + errors)
    ip = one(pitching, "ip") or summary_value("pitching", "inningspitched")
    hits = num(one(pitching, "h") or summary_value("pitching", "hitsallowed"))
    walks = num(one(pitching, "bb") or summary_value("pitching", "walks"))
    strikeouts = num(one(pitching, "so", "k") or summary_value("pitching", "strikeouts"))
    outs = ip_to_outs(ip)
    whip = (hits + walks) * 3 / outs if None not in (hits, walks) and outs else None
    ratio = strikeouts / walks if strikeouts is not None and walks else None
    return {
        "obp_2023": as_rate(obp),
        "iso_2023": as_rate(slg - avg if None not in (slg, avg) else None),
        "whip_2023": as_rate(whip, 6),
        "so_bb_2023": as_rate(ratio, 6),
        "fielding_pct_2023": as_rate(field),
        "avg_2023": as_rate(avg),
        "slg_2023": as_rate(slg),
        "pitching_ip_2023": ip,
        "pitching_hits_allowed_2023": hits,
        "pitching_bb_2023": walks,
        "pitching_so_2023": strikeouts,
    }


def text_totals(text):
    """Read the team totals in a StatCrew text or PDF report."""
    batting, pitching, fielding = {}, {}, {}
    header = []
    for line in text.splitlines():
        cells = line.split()
        keys = [norm(cell) for cell in cells]
        if {"avg", "ab", "slg"} <= set(keys) or {"era", "ip", "bb"} <= set(keys) or (
            {"po", "a", "e", "fld"} <= set(keys)
        ):
            header = keys
            if header and not header[0]:
                header = header[1:]
            if header and header[0] in {"player", "name"}:
                header = header[1:]
            continue
        match = re.match(r"^\s*(?:team\s+)?totals?\b[.\s]*(?=\s*\.?\d)", line, re.I)
        if not match or not header:
            continue
        # Preserve the leading decimal point in rates like .308.
        values = re.sub(r"^\s*(?:team\s+)?totals?\b\.*\s+", "", line, flags=re.I).split()
        if len(values) != len(header):
            continue
        row = dict(zip(header, values))
        if {"avg", "ab", "slg"} <= row.keys() and num(row["ab"]) and not batting:
            batting = row
        if {"era", "ip", "bb"} <= row.keys() and ip_to_outs(row["ip"]) and not pitching:
            pitching = row
        if {"po", "a", "e", "fld"} <= row.keys() and num(row["po"]) and not fielding:
            fielding = row
        if batting and pitching and fielding:
            break
    return stats_values(batting, pitching, fielding, {})


def parse_stats(doc):
    totals = team_table_totals(doc.xpath("//table"))
    if any(totals):
        return stats_values(*totals)
    return text_totals("\n".join(node.text_content() for node in doc.xpath("//pre")))


def pdf_text(body, pages=3):
    reader = PdfReader(body)
    return "\n".join(page.extract_text(extraction_mode="layout") or "" for page in reader.pages[:pages])


def wmt_stats(doc, read):
    payload = doc.xpath('string(//script[@id="__NUXT_DATA__"])')
    if not payload:
        return {}
    state = json.loads(payload)
    if not isinstance(state, list):
        return {}
    index = next((value for value in state if isinstance(value, dict) and any(
        key.startswith(("sport-softball-roster-season-", "sport-w-softbl-roster-season-", "sport-sb-roster-season-"))
        for key in value
    )), {})
    roster_index = next((value for key, value in index.items() if "-roster-season-" in key and value >= 0), None)
    if roster_index is None:
        return {}
    roster = state[roster_index]
    url_index = roster.get("wmt_stats2_iframe_url", -1)
    url = state[url_index] if url_index >= 0 else None
    match = re.fullmatch(r"https://wmt\.games/[^/]+/stats/season/(\d+)", url or "")
    if not match:
        return {}
    info, body = read(f"https://wmt.games/proxy-api/teams/{match[1]}/season")
    if info["status"] != 200 or not body.exists():
        return {}
    data = json.loads(body.read_bytes())
    if "__gz" in data:
        data = json.loads(gzip.decompress(base64.b64decode(data["__gz"])))
    team = data.get("team", {})
    if team.get("id") != int(match[1]) or team.get("academicYear") != 2023 or team.get("sportCode") != "WSB":
        return {}
    tables = {}
    for top in data.get("tabs", []):
        if top["title"] != "Individual":
            continue
        for group in top["children"]:
            if group["title"] != "Overall":
                continue
            for section in group["children"]:
                for table in section["tables"]:
                    footer = table.get("footer", [])
                    if not footer or footer[0][0]["value"] not in {"Total", "Totals"}:
                        continue
                    keys = [norm(cell["label"]) for cell in table["head"]]
                    cells = [str(cell["value"]) for cell in footer[0]
                             for _ in range(cell.get("colspan", 1) or 1)]
                    tables[section["title"]] = dict(zip(keys, cells))
    return stats_values(*(tables.get(key, {}) for key in ("Batting", "Pitching", "Fielding")), {})


def sidearm_box_totals(doc, team):
    payload = doc.xpath('string(//script[@id="__NUXT_DATA__"])')
    if not payload:
        return None
    state = json.loads(payload)
    candidates = [
        state[entry["totals"]] for entry in state
        if isinstance(entry, dict) and {"name", "totals", "isTenantTeam"} <= entry.keys()
        and state[entry["name"]].removesuffix(" Univ.") == team
        and state[entry["isTenantTeam"]] is True
    ]
    if len(candidates) != 1:
        return None
    groups = (
        ("hitting", {"ab": "atBats", "h": "hits", "bb": "walks", "2b": "doubles",
                     "3b": "triples", "hr": "homeRuns", "hbp": "hitByPitch", "sf": "sacrificeFlies"}),
        ("pitching", {"ip": "inningsPitched", "h": "hitsAllowed",
                      "bb": "walksAllowed", "so": "strikeouts"}),
        ("fielding", {"po": "putouts", "a": "assists", "e": "errors"}),
    )
    totals = []
    try:
        for label, names in groups:
            group = state[candidates[0][label]]
            values = {key: str(state[group[name]]) for key, name in names.items()}
            totals.append({key: ip_to_outs(value) if key == "ip" else int(value)
                           for key, value in values.items()})
    except (KeyError, ValueError, TypeError):
        return None
    if totals[1]["ip"] is None or totals[1]["ip"] != totals[2]["po"]:
        return None
    return totals


def stats_from_boxscores(team, schedule, read):
    info, body = read(schedule)
    if info["status"] != 200 or not body.exists():
        return {}
    page = document(body)
    if not season_matches(page, info["final"], "2023"):
        return {}
    record = parse_record(page)
    links = dict.fromkeys(urljoin(info["final"], link) for link in
                          page.xpath('//main//a[contains(@href,"/boxscore/")]/@href'))
    if not record or len(links) != sum(record):
        return {}
    totals = [Counter(), Counter(), Counter()]
    for url in links:
        box_info, box_body = read(url)
        if box_info["status"] != 200 or not box_body.exists():
            return {}
        box = document(box_body)
        title = box.xpath("normalize-space(//title)")
        if not re.search(r"\b\d{1,2}/\d{1,2}/2023\b", title):
            return {}
        values = sidearm_box_totals(box, team)
        if not values:
            return {}
        for season, game in zip(totals, values):
            season.update(game)
    batting, pitching, fielding = [{key: str(value) for key, value in group.items()} for group in totals]
    batting["avg"] = as_rate(Decimal(batting["h"]) / Decimal(batting["ab"]))
    innings, remainder = divmod(int(pitching["ip"]), 3)
    pitching["ip"] = f"{innings}.{remainder}"
    return stats_values(batting, pitching, fielding, {})


def record_from_text(text):
    text = clean(text).replace("–", "-").replace("−", "-")
    if text.lower().startswith("overall"):
        text = text[7:].strip()
    match = re.fullmatch(r"(\d+)\s*-\s*(\d+)(?:\s*-\s*(\d+))?", text)
    if not match:
        match = re.fullmatch(
            r"(?i)Wins\s*(\d+)\s*Losses\s*(\d+)(?:\s*ties?\s*(\d+))?", text
        )
    if match:
        record = tuple(int(part or 0) for part in match.groups())
        if sum(record) > 0:
            return record
    return None


def parse_record(doc):
    for label in doc.xpath('//*[text()[normalize-space()="Overall"]]'):
        for element in (label, label.getparent(), label.getnext()):
            if element is not None and isinstance(element.tag, str):
                record = record_from_text(" ".join(element.itertext()))
                if record:
                    return record
    for table in doc.xpath("//table"):
        for row in table.xpath(".//tr"):
            cells = columns(row)
            if len(cells) >= 2 and cells[0] == "2024":
                record = record_from_text(cells[1].split(" / ")[0])
                if record:
                    return record
            if len(cells) >= 2 and norm(cells[0]) == "overall":
                record = record_from_text(cells[1])
                if record:
                    return record
        headers = [norm(cell) for cell in columns(table.xpath(".//tr")[0])] if table.xpath(".//tr") else []
        result_label = next((key for key in ("timeresults", "results") if key in headers), None)
        if result_label and "date" in headers:
            result_index = headers.index(result_label)
            results = Counter()
            for row in table.xpath(".//tr")[1:]:
                cells = columns(row)
                if len(cells) <= result_index or "exhibition" in " ".join(cells).lower():
                    continue
                match = re.match(r"([WLT]),?\s*(?:Win|Loss|Tie)?\s*\d+\s*-\s*\d+", cells[result_index])
                if match:
                    results[match[1]] += 1
            if results:
                return results["W"], results["L"], results["T"]
    results = Counter()
    for element in doc.xpath('//*[contains(concat(" ", normalize-space(@class), " "), " schedule-item__result ")]'):
        match = re.match(r"([WLT]),?\s*\d+\s*-\s*\d+", element.xpath("normalize-space()"))
        if match and not any("exhibition" in parent.xpath("normalize-space()").lower()
                             for parent in list(element.iterancestors())[:3]):
            results[match[1]] += 1
    if results:
        return results["W"], results["L"], results["T"]
    record = re.search(r"(?im)^\s*Record:\s*(\d+-\d+(?:-\d+)?)", "\n".join(
        node.text_content() for node in doc.xpath("//pre")
    ))
    if record:
        return record_from_text(record[1])
    return None


def document(body):
    return html.parse(str(body), parser=html.HTMLParser(encoding="utf-8"))


def season_matches(doc, final, year):
    title = doc.xpath("normalize-space(//title)")
    headings = [title, *[node.xpath("normalize-space()") for node in doc.xpath("//h1|//main//h2")[:15]]]
    relevant = [heading for heading in headings if any(
        key in heading.lower() for key in ("softball", "schedule", "season statistics")
    )]
    for heading in relevant:
        academic = re.search(r"\b(20\d{2})[-–](\d{2}|20\d{2})\b", heading)
        if academic:
            return year == (academic[2] if len(academic[2]) == 4 else "20" + academic[2])
        years = set(re.findall(r"\b20\d{2}\b", heading))
        if years:
            return year in years
    if year not in set(re.findall(r"(?<!\d)20\d{2}(?!\d)", final)):
        return False
    dates = [cell.strip()[-4:] for cell in doc.xpath("//table//td/text()")
             if re.fullmatch(r"\s*\d{1,2}/\d{1,2}/20\d\d\s*", cell)]
    if dates:
        return Counter(dates).most_common(1)[0][0] == year
    archive = re.search(r"(?<!\d)20\d{2}(?!\d)", final)
    if archive and final.lower().endswith("teamcume.htm") and "season statistics" in title.lower():
        return True
    canonical = doc.xpath('string(//link[@rel="canonical"]/@href)')
    return bool(relevant) and year in canonical


def url_candidates(host, team, part):
    season = "2023" if part == "stats" else "2024"
    default = f"https://{host}/sports/softball/{part}/{season}"
    return list(dict.fromkeys([*SOURCE_OVERRIDES.get(team, {}).get(part, []), default]))


def scrape(team, host, read):
    row = {"team": team}
    notes = []
    best = {}
    for url in url_candidates(host, team, "stats"):
        info, body = read(url)
        if info["status"] != 200 or not body.exists():
            continue
        if body.open("rb").read(4) == b"%PDF":
            report = pdf_text(body)
            if not re.search(r"\b2023\b", report[:1200]):
                continue
            stats = text_totals(report)
        else:
            doc = document(body)
            approved_archive = url in SOURCE_OVERRIDES.get(team, {}).get("stats", [])
            if not season_matches(doc, unquote(info["final"]), "2023") and not (
                approved_archive and url.endswith("/23stats/teamcume.htm")
            ):
                continue
            stats = parse_stats(doc)
            if not stats.get("obp_2023"):
                stats = wmt_stats(doc, read)
        score = sum(stats.get(key) not in (None, "") for key in FIELDS[1:6])
        if score > sum(best.get(key) not in (None, "") for key in FIELDS[1:6]):
            best = stats | {"stats_2023_url": info["final"]}
        if score == 5:
            break
    if team == "Tennessee Tech" and not all(best.get(key) for key in FIELDS[1:6]):
        schedule = "https://ttusports.com/sports/softball/schedule/2022-23"
        stats = stats_from_boxscores(team, schedule, read)
        if stats.get("obp_2023"):
            best = stats | {"stats_2023_url": schedule}
            notes.append("2023 stats calculated from the 50 official game box scores")
    if team in ARCHIVED_STATS and not all(best.get(key) for key in FIELDS[1:6]):
        source, batting, pitching, fielding = ARCHIVED_STATS[team]
        archived = stats_values(batting, pitching, fielding, {})
        if sum(bool(archived.get(key)) for key in FIELDS[1:6]) > sum(
            bool(best.get(key)) for key in FIELDS[1:6]
        ):
            best = archived | {"stats_2023_url": source}
            if team in SUPPLEMENTAL_STATS:
                best["supplemental_2023_url"], note = SUPPLEMENTAL_STATS[team]
                notes.append(note)
    row.update(best)
    missing = [key.removesuffix("_2023") for key in FIELDS[1:6] if not row.get(key)]
    if missing:
        notes.append("2023 team totals unavailable from an official team source" if len(missing) == 5
                     else "2023 unverified: " + ", ".join(missing))
    if team in NO_2024_D1:
        url, note = NO_2024_D1[team]
        row["record_2024_url"] = url
        notes.append(note)
    else:
        for url in url_candidates(host, team, "schedule"):
            info, body = read(url)
            if info["status"] != 200 or not body.exists():
                continue
            doc = document(body)
            if not season_matches(doc, unquote(info["final"]), "2024") and url not in RECORD_HISTORY_URLS:
                continue
            record = parse_record(doc)
            if record:
                wins, losses, ties = record
                row.update(
                    wins_2024=wins, losses_2024=losses, ties_2024=ties,
                    win_pct_2024=as_rate(Decimal(2 * wins + ties) / (2 * sum(record)), 6),
                    record_2024_url=info["final"],
                )
                break
        if "win_pct_2024" not in row and team in ARCHIVED_RECORDS:
            source, (wins, losses, ties) = ARCHIVED_RECORDS[team]
            row.update(
                wins_2024=wins, losses_2024=losses, ties_2024=ties,
                win_pct_2024=as_rate(Decimal(2 * wins + ties) / (2 * (wins + losses + ties)), 6),
                record_2024_url=source,
            )
        if "win_pct_2024" not in row:
            notes.append("2024 overall record unverified")
    row["notes"] = " | ".join(notes)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("d1_softball_2023_2024.csv"))
    parser.add_argument("--cache", type=Path, default=Path(".softball_cache"))
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--timeout", type=int, default=22)
    parser.add_argument("--refresh", action="store_true", help="redownload cached pages")
    parser.add_argument("--team", action="append", help="scrape only the named team (repeatable)")
    args = parser.parse_args()
    if args.workers < 1 or args.timeout < 1:
        parser.error("--workers and --timeout must be positive")
    cohort = dict(line.rsplit(" ", 1) for line in COHORT.strip().splitlines())
    if args.team and set(args.team) - cohort.keys():
        parser.error("unrecognized team: " + ", ".join(sorted(set(args.team) - cohort.keys())))
    args.cache.mkdir(parents=True, exist_ok=True)

    def read(url):
        return fetch(url, args.cache, args.timeout, args.refresh)

    teams = sorted((team, cohort[team]) for team in (set(args.team) if args.team else cohort))
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        rows = list(executor.map(lambda pair: scrape(*pair, read), teams))
    temporary = args.output.with_name(args.output.name + ".tmp")
    with temporary.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(args.output)
    incomplete = Counter(key for row in rows for key in FIELDS[1:7] if not row.get(key)
                         and (key != "win_pct_2024" or row["team"] not in NO_2024_D1))
    print(f"Wrote {len(rows)} teams to {args.output}", file=sys.stderr)
    if incomplete:
        print("Unverified fields: " + ", ".join(f"{key}={count}" for key, count in incomplete.items()),
              file=sys.stderr)


if __name__ == "__main__":
    main()
