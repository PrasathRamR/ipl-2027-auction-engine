"""Deterministic generator for the IPL 2027 Mini-Auction 282-player shortlist.

Produces `players_2027_shortlist.csv` matching the exact IPL 2027 mini-auction pool
dimensions:
- 282 shortlisted players total (208 Indian, 74 Overseas)
- Realistic IPL auction sets (Marquee, Capped Batters/All-Rounders/WKs/Pacers/Spinners,
  and Uncapped sets)
- Tactical archetype memberships and T20 phase-impact analytics features

You can replace `players_2027_shortlist.csv` with the official BCCI shortlist CSV
using the same schema before Dec 16, 2026.
"""

from __future__ import annotations

import csv
import json
import random
from pathlib import Path

RNG = random.Random(20271216)

INDIAN_FIRST = [
    "Aarav", "Abhinav", "Aditya", "Akash", "Ankit", "Anuj", "Arjun", "Aryan",
    "Ashutosh", "Atharva", "Avinash", "Ayush", "Bhuvnesh", "Chetan", "Darshan",
    "Deepak", "Dev", "Dhruv", "Gaurav", "Harsh", "Harshit", "Himanshu", "Ishan",
    "Jitesh", "Karan", "Kartik", "Kedar", "Keshav", "Krunal", "Kunal", "Lalit",
    "Madhav", "Manan", "Manish", "Mayank", "Mohit", "Mukesh", "Naman", "Nikhil",
    "Nishant", "Nitish", "Parth", "Piyush", "Prabhsimran", "Pradeep", "Pranav",
    "Prashant", "Prithvi", "Priyam", "Raghav", "Rahul", "Rajat", "Rajvardhan",
    "Ramesh", "Rishi", "Riyan", "Rohan", "Rohit", "Sagar", "Sai", "Sameer",
    "Sandeep", "Sanjay", "Sarfaraz", "Saurabh", "Shahbaz", "Shashank", "Shivam",
    "Shreyas", "Shubham", "Siddharth", "Simarjeet", "Suyash", "Swapnil", "Tanmay",
    "Tanush", "Tushar", "Uday", "Umran", "Upendra", "Vaibhav", "Varun", "Vasu",
    "Venkatesh", "Vidwath", "Vicky", "Vijay", "Vikram", "Vinay", "Vipraj",
    "Vishnu", "Vivek", "Vivrant", "Yash", "Yashasvi", "Yudhvir",
]

INDIAN_LAST = [
    "Agarwal", "Bhatia", "Bishnoi", "Chahar", "Chauhan", "Chawla", "Deshpande",
    "Dube", "Garg", "Gill", "Goyal", "Gupta", "Hooda", "Iyer", "Jaiswal",
    "Joshi", "Kamboj", "Kaul", "Khanna", "Kulkarni", "Kumar", "Lomror",
    "Mavi", "Mehta", "Mishra", "More", "Nagarkoti", "Nair", "Negi", "Nehra",
    "Pandey", "Panchal", "Patel", "Patidar", "Porel", "Prabhudessai", "Rana",
    "Rao", "Rathi", "Rawat", "Reddy", "Saini", "Sakariya", "Samson", "Sangwan",
    "Saxena", "Sen", "Sethi", "Shah", "Sharma", "Shetty", "Shinde", "Shorey",
    "Shukla", "Sindhu", "Singh", "Solanki", "Srivastava", "Sudharsan", "Suthar",
    "Tewatia", "Thakur", "Tiwari", "Tomar", "Tripathi", "Tyagi", "Unadkat",
    "Varma", "Verma", "Vohra", "Wadhera", "Yadav",
]

OVERSEAS_PROFILES = [
    ("Australia", ["Liam", "Cooper", "Mitchell", "Josh", "Spencer", "Xavier", "Sean", "Matt", "Ben", "Aaron", "Jake", "Nathan", "Riley", "Cameron", "Ashton"], ["Connolly", "Short", "Hardie", "Bartlett", "Johnson", "Abbott", "McDermott", "Ellis", "Dwarshuis", "Turner", "Sangha", "Philippe", "Meredith", "Stoinis", "Green"]),
    ("England", ["Will", "Jamie", "Sam", "Jacob", "Rehan", "Brydon", "Gus", "Tom", "Jordan", "Luke", "Dan", "Olly", "Chris", "Ben", "Saqib"], ["Jacks", "Smith", "Curran", "Bethell", "Ahmed", "Carse", "Atkinson", "Banton", "Cox", "Wood", "Mousley", "Stone", "Woakes", "Duckett", "Mahmood"]),
    ("South Africa", ["Dewald", "Tristan", "Gerald", "Marco", "Corbin", "Ryan", "Kwena", "Donovan", "Nandre", "Lungi", "Keshav", "Rassie", "Tabraiz", "Ottneil", "Wiaan"], ["Brevis", "Stubbs", "Coetzee", "Jansen", "Bosch", "Rickelton", "Maphaka", "Ferreira", "Burger", "Ngidi", "Maharaj", "van der Dussen", "Shamsi", "Baartman", "Mulder"]),
    ("New Zealand", ["Finn", "Rachin", "Glenn", "Devon", "Will", "Kyle", "Adam", "Ben", "Lockie", "Michael", "Mitchell", "Tim", "Mark", "Daryl", "Matt"], ["Allen", "Ravindra", "Phillips", "Conway", "O'Rourke", "Jamieson", "Milne", "Sears", "Ferguson", "Bracewell", "Santner", "Seifert", "Chapman", "Mitchell", "Henry"]),
    ("West Indies", ["Sherfane", "Romario", "Alzarri", "Shamar", "Akeal", "Gudakesh", "Brandon", "Kyle", "Roston", "Obed", "Johnson", "Shai", "Jason", "Matthew"], ["Rutherford", "Shepherd", "Joseph", "Joseph", "Hosein", "Motie", "King", "Mayers", "Chase", "McCoy", "Charles", "Hope", "Holder", "Forde"]),
    ("Sri Lanka", ["Wanindu", "Maheesh", "Nuwan", "Dunith", "Kamindu", "Charith", "Kusal", "Dushmantha", "Dilshan", "Dasun"], ["Hasaranga", "Theekshana", "Thushara", "Wellalage", "Mendis", "Asalanka", "Perera", "Chameera", "Madushanka", "Shanaka"]),
    ("Afghanistan", ["Azmatullah", "Allah", "Naveen", "Fazalhaq", "Rahmanullah", "Noor", "Mujeeb", "Mohammad", "Sediqullah", "Gulbadin"], ["Omarzai", "Ghazanfar", "ul-Haq", "Farooqi", "Gurbaz", "Ahmad", "Ur Rahman", "Nabi", "Atal", "Naib"]),
]

# Sets structure totaling exactly 282 players: 208 Indian, 74 Overseas
SET_BLUEPRINT = [
    # (set_number, set_code, category, is_capped, indian_count, overseas_count, base_prices, roles_pool)
    (1, "M1", "MARQUEE", True, 4, 6, [200], ["PP_OPENER", "FINISHER", "PACE_AR", "DEATH_PACER", "QUALITY_SPINNER", "WK_BATTER"]),
    (2, "BA1", "BATTERS_CAPPED", True, 10, 8, [150, 200, 100], ["PP_OPENER", "ANCHOR_TOP", "SPIN_BASHER_MID", "FINISHER"]),
    (3, "AL1", "ALL_ROUNDERS_CAPPED", True, 10, 10, [150, 200, 100], ["PACE_AR", "SPIN_AR", "FINISHER"]),
    (4, "WK1", "WICKETKEEPERS_CAPPED", True, 7, 7, [100, 150, 200], ["WK_BATTER", "PP_OPENER", "FINISHER"]),
    (5, "FA1", "FAST_BOWLERS_CAPPED", True, 12, 14, [150, 200, 100], ["PP_PACER", "DEATH_PACER"]),
    (6, "SP1", "SPINNERS_CAPPED", True, 10, 9, [100, 150, 200], ["QUALITY_SPINNER", "SPIN_AR"]),
    (7, "BA2", "BATTERS_CAPPED_2", True, 11, 6, [75, 100], ["PP_OPENER", "ANCHOR_TOP", "SPIN_BASHER_MID", "FINISHER"]),
    (8, "AL2", "ALL_ROUNDERS_CAPPED_2", True, 10, 7, [75, 100], ["PACE_AR", "SPIN_AR"]),
    (9, "FA2", "FAST_BOWLERS_CAPPED_2", True, 10, 7, [75, 100], ["PP_PACER", "DEATH_PACER"]),
    (10, "UBA1", "UNCAPPED_BATTERS", False, 34, 0, [30, 40, 50], ["PP_OPENER", "ANCHOR_TOP", "SPIN_BASHER_MID", "FINISHER"]),
    (11, "UAL1", "UNCAPPED_ALL_ROUNDERS", False, 32, 0, [30, 40, 50], ["PACE_AR", "SPIN_AR"]),
    (12, "UWK1", "UNCAPPED_WICKETKEEPERS", False, 14, 0, [30, 40], ["WK_BATTER"]),
    (13, "UFA1", "UNCAPPED_FAST_BOWLERS", False, 26, 0, [30, 40, 50], ["PP_PACER", "DEATH_PACER"]),
    (14, "USP1", "UNCAPPED_SPINNERS", False, 18, 0, [30, 40], ["QUALITY_SPINNER", "SPIN_AR"]),
]

PRIMARY_ROLE_MAP = {
    "PP_OPENER": "BATTER",
    "ANCHOR_TOP": "BATTER",
    "SPIN_BASHER_MID": "BATTER",
    "FINISHER": "BATTER",
    "WK_BATTER": "WICKETKEEPER",
    "PACE_AR": "ALL_ROUNDER",
    "SPIN_AR": "ALL_ROUNDER",
    "PP_PACER": "BOWLER",
    "DEATH_PACER": "BOWLER",
    "QUALITY_SPINNER": "BOWLER",
}

SECONDARY_SYNERGY = {
    "PP_OPENER": ["ANCHOR_TOP", "SPIN_BASHER_MID"],
    "ANCHOR_TOP": ["PP_OPENER", "SPIN_BASHER_MID"],
    "SPIN_BASHER_MID": ["FINISHER", "ANCHOR_TOP"],
    "FINISHER": ["SPIN_BASHER_MID"],
    "WK_BATTER": ["PP_OPENER", "FINISHER", "SPIN_BASHER_MID"],
    "PACE_AR": ["FINISHER", "PP_PACER", "DEATH_PACER"],
    "SPIN_AR": ["SPIN_BASHER_MID", "QUALITY_SPINNER", "FINISHER"],
    "PP_PACER": ["DEATH_PACER"],
    "DEATH_PACER": ["PP_PACER"],
    "QUALITY_SPINNER": ["SPIN_AR"],
}


def build_archetype_weights(primary_arch: str, tier_strength: float) -> dict[str, float]:
    weights = {primary_arch: round(min(1.0, max(0.35, tier_strength)), 2)}
    sec_candidates = SECONDARY_SYNERGY[primary_arch]
    if sec_candidates and RNG.random() < 0.72:
        sec = RNG.choice(sec_candidates)
        weights[sec] = round(min(0.85, max(0.2, tier_strength * RNG.uniform(0.45, 0.78))), 2)
    return weights


def generate() -> None:
    out_path = Path(__file__).parent / "players_2027_shortlist.csv"

    used_names: set[str] = set()

    def next_indian_name() -> str:
        while True:
            name = f"{RNG.choice(INDIAN_FIRST)} {RNG.choice(INDIAN_LAST)}"
            if name not in used_names:
                used_names.add(name)
                return name

    def next_overseas_name() -> tuple[str, str]:
        while True:
            nat, firsts, lasts = RNG.choice(OVERSEAS_PROFILES)
            name = f"{RNG.choice(firsts)} {RNG.choice(lasts)}"
            if name not in used_names:
                used_names.add(name)
                return name, nat

    rows: list[dict[str, object]] = []
    lot = 1
    indian_total = 0
    overseas_total = 0

    for set_num, set_code, category, is_capped, ind_n, os_n, base_prices, arch_pool in SET_BLUEPRINT:
        entries = [(False, i) for i in range(ind_n)] + [(True, i) for i in range(os_n)]
        RNG.shuffle(entries)

        for is_os, _ in entries:
            if is_os:
                full_name, nationality = next_overseas_name()
                overseas_total += 1
            else:
                full_name = next_indian_name()
                nationality = "India"
                indian_total += 1

            primary_arch = RNG.choice(arch_pool)
            primary_role = PRIMARY_ROLE_MAP[primary_arch]
            base_price = RNG.choice(base_prices)

            # Quality curve by set tier
            if set_num == 1:
                vorp = round(RNG.uniform(7.6, 9.6), 2)
                tier_strength = RNG.uniform(0.82, 0.98)
                intrinsic = int(round(RNG.uniform(650, 1450) / 25) * 25)
            elif set_num <= 6:
                vorp = round(RNG.uniform(5.6, 8.3), 2)
                tier_strength = RNG.uniform(0.65, 0.88)
                intrinsic = int(round(RNG.uniform(250, 950) / 25) * 25)
            elif set_num <= 9:
                vorp = round(RNG.uniform(4.2, 6.6), 2)
                tier_strength = RNG.uniform(0.52, 0.74)
                intrinsic = int(round(RNG.uniform(100, 450) / 20) * 20)
            else:
                # Uncapped Indian domestic talent (some breakout gems!)
                breakout = RNG.random() < 0.14
                vorp = round(RNG.uniform(5.8, 7.6) if breakout else RNG.uniform(2.8, 5.4), 2)
                tier_strength = RNG.uniform(0.62, 0.80) if breakout else RNG.uniform(0.35, 0.58)
                intrinsic = int(round((RNG.uniform(140, 480) if breakout else RNG.uniform(30, 120)) / 10) * 10)

            # Slight Indian scarcity premium in mini-auction
            if not is_os and vorp >= 6.2:
                intrinsic = int(round(intrinsic * 1.12 / 10) * 10)

            intrinsic = max(base_price, intrinsic)
            archetype_weights = build_archetype_weights(primary_arch, tier_strength)

            pp_imp = round(RNG.uniform(0.5, 1.0) * (vorp / 10.0), 3)
            mid_imp = round(RNG.uniform(0.45, 1.0) * (vorp / 10.0), 3)
            death_imp = round(RNG.uniform(0.45, 1.0) * (vorp / 10.0), 3)
            if primary_arch in {"PP_OPENER", "PP_PACER"}:
                pp_imp = round(min(1.0, pp_imp * 1.25), 3)
            elif primary_arch in {"SPIN_BASHER_MID", "QUALITY_SPINNER", "SPIN_AR"}:
                mid_imp = round(min(1.0, mid_imp * 1.25), 3)
            elif primary_arch in {"FINISHER", "DEATH_PACER", "PACE_AR"}:
                death_imp = round(min(1.0, death_imp * 1.25), 3)

            availability = round(RNG.uniform(0.88, 1.0) if is_os else RNG.uniform(0.95, 1.0), 2)

            rows.append(
                {
                    "lot_number": lot,
                    "set_number": set_num,
                    "set_code": set_code,
                    "set_category": category,
                    "full_name": full_name,
                    "nationality": nationality,
                    "is_overseas": str(is_os).lower(),
                    "is_capped": str(is_capped).lower(),
                    "primary_role": primary_role,
                    "tactical_archetypes": json.dumps(archetype_weights),
                    "base_price_lakhs": base_price,
                    "vorp_overall": vorp,
                    "pp_impact": pp_imp,
                    "mid_impact": mid_imp,
                    "death_impact": death_imp,
                    "availability_factor": availability,
                    "intrinsic_value_lakhs": intrinsic,
                }
            )
            lot += 1

    assert len(rows) == 282, f"Expected 282 players, got {len(rows)}"
    assert indian_total == 208, f"Expected 208 Indian players, got {indian_total}"
    assert overseas_total == 74, f"Expected 74 Overseas players, got {overseas_total}"

    fieldnames = list(rows[0].keys())
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Generated {len(rows)} players ({indian_total} Indian, {overseas_total} Overseas) -> {out_path}")


if __name__ == "__main__":
    generate()
