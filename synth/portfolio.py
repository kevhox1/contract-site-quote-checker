"""The 22 extra contract sites in Halden's external manufacturing portfolio. All fictional.
Each site gets its own products, prices, issue profile and package size, from one fixed seed."""
from __future__ import annotations

import math
import random

# code: (name, batch units, conversion $ per lot at a typical site, materials $, content uniformity on every lot)
CATALOG = {
    "APAP500": ("Acetaminophen 500 mg Caplets", 1_500_000, 38500, 20800, False),
    "APAP325": ("Acetaminophen 325 mg Tablets", 2_000_000, 30400, 15600, False),
    "IBU200": ("Ibuprofen 200 mg Tablets", 2_000_000, 31200, 17400, False),
    "NAP220": ("Naproxen Sodium 220 mg Tablets", 1_200_000, 38500, 22300, False),
    "ASA81": ("Aspirin 81 mg Chewable Tablets", 3_000_000, 22600, 9800, False),
    "FEX180": ("Fexofenadine HCl 180 mg Tablets", 1_000_000, 33800, 18900, False),
    "DPH25": ("Diphenhydramine HCl 25 mg Tablets", 2_000_000, 20200, 7400, False),
    "MEC25": ("Meclizine HCl 25 mg Tablets", 1_000_000, 18600, 5900, False),
    "CET10": ("Cetirizine 10 mg Tablets", 1_000_000, 22800, 9600, True),
    "LEV5": ("Levocetirizine 5 mg Tablets", 1_000_000, 21400, 7100, True),
    "LOR10": ("Loratadine 10 mg Tablets", 1_000_000, 23000, 8200, True),
    "FAM20": ("Famotidine 20 mg Tablets", 1_500_000, 26100, 10600, True),
    "LOP2": ("Loperamide HCl 2 mg Caplets", 1_000_000, 19800, 5200, True),
    "CPM4": ("Chlorpheniramine Maleate 4 mg Tablets", 1_500_000, 17600, 4100, True),
    "PHE10": ("Phenylephrine HCl 10 mg Tablets", 1_500_000, 17200, 3900, True),
}
BASE = {"P-PKG": 410, "T-APP": 150, "T-ID": 350, "T-ASY": 650, "T-RS": 850, "T-DIS": 750, "T-CU": 950, "T-MIC": 600,
        "T-KF": 300, "F-DOC": 200, "S-PVX": 6500, "S-RET": 1450}

SITES = [  # name, short, city, prefix, account manager, title
    ("Ashcombe Pharma Manufacturing", "Ashcombe", "Greenville, SC", "AS", "Lena Hartmann", "Account Manager"),
    ("Corlett Contract Solutions", "Corlett", "Grand Rapids, MI", "CO", "Daniel Osei", "Client Services Manager"),
    ("Redfern Health Products", "Redfern", "Lakeland, FL", "RH", "Sofia Marquez", "Account Manager"),
    ("Tamarack Tablet Works", "Tamarack", "Brampton, ON", "TT", "Arjun Mehta", "Business Manager"),
    ("Kestrel Point Manufacturing", "Kestrel", "Ponce, PR", "KP", "Isabel Rivera", "Account Manager"),
    ("Pellston Labs", "Pellston", "Sioux Falls, SD", "PL", "Grant Lindqvist", "Program Manager"),
    ("Oxbow River Pharma", "Oxbow", "Chattanooga, TN", "OX", "Monique Baptiste", "Account Manager"),
    ("Silverbirch Contract Pharma", "Silverbirch", "Mississauga, ON", "SB", "Wei Zhang", "Client Services Manager"),
    ("Quillan Manufacturing Group", "Quillan", "Ogden, UT", "QM", "Tessa Brandt", "Account Director"),
    ("Elsmere Pharmaceutical Services", "Elsmere", "Lexington, KY", "EL", "Omar Haddad", "Account Manager"),
    ("Juniper Hollow Labs", "Juniper", "Boise, ID", "JH", "Rachel Ostrowski", "Program Manager"),
    ("Vantorre Pharma", "Vantorre", "Laval, QC", "VT", "Julien Tremblay", "Account Manager"),
    ("Westgate Tableting", "Westgate", "Columbus, OH", "WG", "Keisha Monroe", "Client Services Manager"),
    ("Harrowgate Health Manufacturing", "Harrowgate", "Richmond, VA", "HG", "Peter Vasquez", "Account Manager"),
    ("Caldera Peak Pharma", "Caldera", "Tempe, AZ", "CP", "Nadia Petrova", "Business Manager"),
    ("Fenwick Solid Dose", "Fenwick", "Lancaster, PA", "FW", "Colin Mahoney", "Account Manager"),
    ("Bramblewood Pharma", "Bramblewood", "Asheville, NC", "BR", "Hannah Okoro", "Program Manager"),
    ("Glenhaven Contract Labs", "Glenhaven", "Rochester, NY", "GH", "Victor Lam", "Account Manager"),
    ("Coralline Pharma Services", "Coralline", "Caguas, PR", "CR", "Marisol Ortega", "Client Services Manager"),
    ("Thistledown Manufacturing", "Thistledown", "Winnipeg, MB", "TD", "Ewan MacLeod", "Account Manager"),
    ("Alder Creek Pharma", "Alder", "Spokane, WA", "AL", "Priyanka Rao", "Account Director"),
    ("Sablewood Pharma", "Sablewood", "Joplin, MO", "SW", "Marcus Reyes", "Account Manager"),
]
# how a site tends to get quotes wrong: weights over the 11 planted types
STYLES = {
    "testing": {"cu_not_required": 4, "micro_not_due": 4, "dis_over": 3, "pv_commercial": 1, "duplicate": 1, "above_rate": 1},
    "pricing": {"above_rate": 4, "early_increase": 1, "handling_over": 2, "expedite_unrequested": 2, "math_error": 1, "dis_over": 1},
    "admin": {"duplicate": 3, "math_error": 3, "site_error_retest": 1, "above_rate": 1, "micro_not_due": 1},
    "mixed": {"cu_not_required": 2, "micro_not_due": 2, "dis_over": 2, "pv_commercial": 1, "above_rate": 2, "early_increase": 1,
              "handling_over": 1, "site_error_retest": 1, "duplicate": 2, "math_error": 1, "expedite_unrequested": 1},
}
CAP = {"early_increase": 1, "pv_commercial": 2, "handling_over": 2, "math_error": 3, "expedite_unrequested": 2}


def build() -> dict:
    rng = random.Random(2027)
    cu = [c for c, v in CATALOG.items() if v[4]]
    wv = [c for c, v in CATALOG.items() if not v[4]]
    out = {}
    for n, (site, short, city, prefix, am, title) in enumerate(SITES):
        k = rng.choice([2, 3, 3, 3, 4])
        codes = [rng.choice(wv), rng.choice(cu)]
        codes += rng.sample([c for c in CATALOG if c not in codes], k - 2)
        conv_f, test_f = rng.uniform(0.86, 1.18), rng.uniform(0.86, 1.2)
        products = []
        for i, c in enumerate(codes):
            name, units, conv, mats, cu_all = CATALOG[c]
            products.append((c, name, f"TP-{1000 + 40 * n + 7 * i + rng.randrange(0, 6):04d}", round(conv * conv_f * rng.uniform(0.95, 1.05) / 100) * 100,
                             units, units // 100_000, round(mats * rng.uniform(0.96, 1.06) / 100) * 100, cu_all))
        prices = {c: round(b * test_f * rng.uniform(0.93, 1.08) / 5) * 5 for c, b in BASE.items()}
        inc = rng.choice(products)
        tier = rng.choices(["tight", "typical", "loose"], [5, 9, 6])[0]
        n_iss = {"tight": rng.randrange(2, 6), "typical": rng.randrange(6, 12), "loose": rng.randrange(12, 19)}[tier]
        style = rng.choice(list(STYLES))
        w = dict(STYLES[style])
        if k < 2 or True:
            w.setdefault("site_error_retest", 0)
        cap = {**CAP, "site_error_retest": k - 1}
        issues = []
        while len(issues) < n_iss:
            t = rng.choices(list(w), list(w.values()))[0]
            if issues.count(t) < cap.get(t, 99):
                issues.append(t)
        questions = ["price_term"] + [q for q in ("sop_line", "kf_line") if rng.random() < 0.5]
        tags = n_iss + 6 + len(questions)
        planned = min(8, max(4, math.ceil((tags * 0.75 + 2) / k)))
        out[f"s{n + 1:02d}"] = dict(seed=100 + 13 * n, site=site, short=short, city=city, prefix=prefix, am=am, am_title=title,
                                    products=products, increase=(inc[0], round(inc[3] * rng.uniform(1.03, 1.05) / 100) * 100),
                                    variant=n % 2, mult=1.0, prices=prices, planned=planned, issues=issues, extra=[],
                                    questions=questions, tier=tier, style=style)
    return out


PORTFOLIO = build()
# Corlett: 2 products x 8 lots cannot hold 18 planted issues plus the decoys; keep its first 14.
PORTFOLIO["s02"]["issues"] = PORTFOLIO["s02"]["issues"][:14]
