"""Build official `retained_squads_2027.json` and sync `franchises_2027.json`.

Computes each franchise's `retained_indian_count`, `retained_overseas_count`,
and data-driven `retained_archetype_coverage` directly from the 184 official
IPL 2027 retained & traded-in players.
"""

from __future__ import annotations

import json
from pathlib import Path

PURSE_CAP_LAKHS = 13000

# Official IPL 2027 pre-auction purse breakdown (total remaining = 29,560 Lakhs = ₹295.60 Cr)
# Source: https://www.iplt20.com/auction/2027/teams?team=MI
OFFICIAL_REMAINING_PURSE_LAKHS: dict[str, int] = {
    "LSG": 4745,
    "KKR": 4165,
    "SRH": 4015,
    "DC": 3950,
    "MI": 3025,
    "CSK": 2805,
    "RR": 2705,
    "PBKS": 1860,
    "RCB": 1415,
    "GT": 875,
}

# Format per player tuple:
# (full_name, country, role, acquisition_type, vorp_overall, tactical_archetypes, is_captain)
RAW_SQUADS: dict[str, list[tuple]] = {
    "CSK": [
        ("Ruturaj Gaikwad", "India", "BATTER", "RETAINED", 8.8, {"PP_OPENER": 0.90, "ANCHOR_TOP": 0.92}, True),
        ("Sanju Samson", "India", "WICKETKEEPER", "TRADED_IN", 8.9, {"WK_BATTER": 0.92, "PP_OPENER": 0.80, "SPIN_BASHER_MID": 0.78}, False),
        ("Shivam Dube", "India", "ALL_ROUNDER", "RETAINED", 8.3, {"SPIN_BASHER_MID": 0.94, "FINISHER": 0.72, "PACE_AR": 0.42}, False),
        ("Noor Ahmad", "Afghanistan", "BOWLER", "RETAINED", 8.7, {"QUALITY_SPINNER": 0.95}, False),
        ("Rahul Chahar", "India", "BOWLER", "RETAINED", 7.3, {"QUALITY_SPINNER": 0.76}, False),
        ("Mukesh Choudhary", "India", "BOWLER", "RETAINED", 6.9, {"PP_PACER": 0.74}, False),
        ("Anshul Kamboj", "India", "ALL_ROUNDER", "RETAINED", 7.1, {"PP_PACER": 0.72, "PACE_AR": 0.55}, False),
        ("Ayush Mhatre", "India", "BATTER", "RETAINED", 6.8, {"PP_OPENER": 0.74}, False),
        ("Shreyas Gopal", "India", "BOWLER", "RETAINED", 6.6, {"QUALITY_SPINNER": 0.68}, False),
        ("Sarfaraz Khan", "India", "BATTER", "RETAINED", 6.8, {"SPIN_BASHER_MID": 0.70, "ANCHOR_TOP": 0.62}, False),
        ("Urvil Patel", "India", "WICKETKEEPER", "RETAINED", 6.7, {"WK_BATTER": 0.66, "PP_OPENER": 0.70}, False),
        ("Kartik Sharma", "India", "WICKETKEEPER", "RETAINED", 5.8, {"WK_BATTER": 0.52, "FINISHER": 0.48}, False),
        ("Ramakrishna Ghosh", "India", "ALL_ROUNDER", "RETAINED", 5.5, {"PACE_AR": 0.48}, False),
        ("Gurjapneet Singh", "India", "BOWLER", "RETAINED", 6.4, {"PP_PACER": 0.64, "DEATH_PACER": 0.45}, False),
        ("Akeal Hosein", "West Indies", "BOWLER", "RETAINED", 7.8, {"QUALITY_SPINNER": 0.80, "SPIN_AR": 0.52}, False),
        ("Dewald Brevis", "South Africa", "BATTER", "RETAINED", 7.9, {"SPIN_BASHER_MID": 0.84, "FINISHER": 0.68}, False),
        ("Jamie Overton", "England", "ALL_ROUNDER", "RETAINED", 7.5, {"PACE_AR": 0.76, "FINISHER": 0.70, "DEATH_PACER": 0.48}, False),
        ("Jack Edwards", "Australia", "ALL_ROUNDER", "TRADED_IN", 6.9, {"PACE_AR": 0.68, "PP_PACER": 0.50}, False),
        ("Liam Livingstone", "England", "ALL_ROUNDER", "TRADED_IN", 8.2, {"FINISHER": 0.85, "SPIN_BASHER_MID": 0.82, "SPIN_AR": 0.65}, False),
    ],
    "MI": [
        ("Rohit Sharma", "India", "BATTER", "RETAINED", 8.5, {"PP_OPENER": 0.88, "ANCHOR_TOP": 0.72}, False),
        ("Suryakumar Yadav", "India", "BATTER", "RETAINED", 9.5, {"SPIN_BASHER_MID": 0.98, "FINISHER": 0.84}, True),
        ("Jasprit Bumrah", "India", "BOWLER", "RETAINED", 9.8, {"DEATH_PACER": 1.00, "PP_PACER": 0.94}, False),
        ("Tilak Varma", "India", "BATTER", "RETAINED", 8.8, {"SPIN_BASHER_MID": 0.88, "ANCHOR_TOP": 0.84, "FINISHER": 0.62}, False),
        ("Naman Dhir", "India", "ALL_ROUNDER", "RETAINED", 7.7, {"FINISHER": 0.78, "SPIN_BASHER_MID": 0.70, "SPIN_AR": 0.42}, False),
        ("Arshdeep Singh", "India", "BOWLER", "TRADED_IN", 9.1, {"PP_PACER": 0.92, "DEATH_PACER": 0.90}, False),
        ("Shardul Thakur", "India", "ALL_ROUNDER", "RETAINED", 7.3, {"PACE_AR": 0.72, "DEATH_PACER": 0.52}, False),
        ("Quinton de Kock", "South Africa", "WICKETKEEPER", "RETAINED", 8.4, {"WK_BATTER": 0.88, "PP_OPENER": 0.88}, False),
        ("Will Jacks", "England", "ALL_ROUNDER", "RETAINED", 8.2, {"PP_OPENER": 0.82, "SPIN_BASHER_MID": 0.76, "SPIN_AR": 0.58}, False),
        ("Sherfane Rutherford", "West Indies", "BATTER", "RETAINED", 7.7, {"FINISHER": 0.84, "SPIN_BASHER_MID": 0.60}, False),
        ("Ryan Rickelton", "South Africa", "WICKETKEEPER", "RETAINED", 8.1, {"WK_BATTER": 0.84, "PP_OPENER": 0.82}, False),
        ("Mitchell Santner", "New Zealand", "ALL_ROUNDER", "RETAINED", 8.3, {"SPIN_AR": 0.88, "QUALITY_SPINNER": 0.84}, False),
        ("Ashwani Kumar", "India", "BOWLER", "RETAINED", 6.7, {"PP_PACER": 0.66, "DEATH_PACER": 0.56}, False),
        ("Raghu Sharma", "India", "BOWLER", "RETAINED", 5.8, {"QUALITY_SPINNER": 0.54}, False),
        ("Raj Bawa", "India", "ALL_ROUNDER", "RETAINED", 6.2, {"PACE_AR": 0.58}, False),
        ("Corbin Bosch", "South Africa", "ALL_ROUNDER", "RETAINED", 7.2, {"PACE_AR": 0.72, "DEATH_PACER": 0.58}, False),
    ],
    "RCB": [
        ("Virat Kohli", "India", "BATTER", "RETAINED", 9.3, {"PP_OPENER": 0.90, "ANCHOR_TOP": 0.96}, False),
        ("Rajat Patidar", "India", "BATTER", "RETAINED", 8.7, {"SPIN_BASHER_MID": 0.94, "ANCHOR_TOP": 0.70}, True),
        ("Devdutt Padikkal", "India", "BATTER", "RETAINED", 7.4, {"ANCHOR_TOP": 0.76, "PP_OPENER": 0.66}, False),
        ("Jitesh Sharma", "India", "WICKETKEEPER", "RETAINED", 8.0, {"WK_BATTER": 0.84, "FINISHER": 0.82}, False),
        ("Krunal Pandya", "India", "ALL_ROUNDER", "RETAINED", 8.0, {"SPIN_AR": 0.84, "QUALITY_SPINNER": 0.72}, False),
        ("Bhuvneshwar Kumar", "India", "BOWLER", "RETAINED", 8.2, {"PP_PACER": 0.90, "DEATH_PACER": 0.68}, False),
        ("Venkatesh Iyer", "India", "ALL_ROUNDER", "RETAINED", 8.1, {"SPIN_BASHER_MID": 0.80, "PACE_AR": 0.62, "PP_OPENER": 0.62}, False),
        ("Yash Dayal", "India", "BOWLER", "RETAINED", 7.8, {"PP_PACER": 0.80, "DEATH_PACER": 0.76}, False),
        ("Suyash Sharma", "India", "BOWLER", "RETAINED", 7.6, {"QUALITY_SPINNER": 0.80}, False),
        ("Rasikh Dar", "India", "BOWLER", "RETAINED", 7.3, {"DEATH_PACER": 0.76, "PP_PACER": 0.54}, False),
        ("Abhinandan Singh", "India", "BOWLER", "RETAINED", 5.8, {"PP_PACER": 0.54}, False),
        ("Vicky Ostwal", "India", "ALL_ROUNDER", "RETAINED", 6.2, {"SPIN_AR": 0.58, "QUALITY_SPINNER": 0.56}, False),
        ("Kanishk Chouhan", "India", "ALL_ROUNDER", "RETAINED", 5.6, {"SPIN_AR": 0.50}, False),
        ("Phil Salt", "England", "WICKETKEEPER", "RETAINED", 8.9, {"PP_OPENER": 0.94, "WK_BATTER": 0.84}, False),
        ("Tim David", "Australia", "BATTER", "RETAINED", 8.5, {"FINISHER": 0.94, "SPIN_BASHER_MID": 0.62}, False),
        ("Josh Hazlewood", "Australia", "BOWLER", "RETAINED", 9.2, {"PP_PACER": 0.94, "DEATH_PACER": 0.88}, False),
        ("Romario Shepherd", "West Indies", "ALL_ROUNDER", "RETAINED", 7.8, {"PACE_AR": 0.76, "FINISHER": 0.82, "DEATH_PACER": 0.52}, False),
        ("Nuwan Thushara", "Sri Lanka", "BOWLER", "RETAINED", 7.8, {"DEATH_PACER": 0.84, "PP_PACER": 0.70}, False),
        ("Jordan Cox", "England", "WICKETKEEPER", "RETAINED", 7.2, {"WK_BATTER": 0.72, "SPIN_BASHER_MID": 0.66}, False),
        ("Jacob Duffy", "New Zealand", "BOWLER", "RETAINED", 7.5, {"PP_PACER": 0.78, "DEATH_PACER": 0.62}, False),
    ],
    "KKR": [
        ("Rinku Singh", "India", "BATTER", "RETAINED", 8.7, {"FINISHER": 0.94, "SPIN_BASHER_MID": 0.72}, False),
        ("Angkrish Raghuvanshi", "India", "BATTER", "RETAINED", 7.7, {"ANCHOR_TOP": 0.78, "PP_OPENER": 0.70}, False),
        ("Ramandeep Singh", "India", "ALL_ROUNDER", "RETAINED", 7.6, {"FINISHER": 0.80, "PACE_AR": 0.62}, False),
        ("Harshit Rana", "India", "BOWLER", "RETAINED", 8.4, {"DEATH_PACER": 0.84, "PP_PACER": 0.78}, False),
        ("Vaibhav Arora", "India", "BOWLER", "RETAINED", 7.6, {"PP_PACER": 0.82}, False),
        ("Varun Chakaravarthy", "India", "BOWLER", "RETAINED", 9.3, {"QUALITY_SPINNER": 0.98}, False),
        ("Manish Pandey", "India", "BATTER", "RETAINED", 6.6, {"ANCHOR_TOP": 0.66}, False),
        ("Anukul Roy", "India", "ALL_ROUNDER", "RETAINED", 6.8, {"SPIN_AR": 0.68, "QUALITY_SPINNER": 0.58}, False),
        ("Kartik Tyagi", "India", "BOWLER", "RETAINED", 6.7, {"DEATH_PACER": 0.66, "PP_PACER": 0.58}, False),
        ("Prashant Solanki", "India", "BOWLER", "RETAINED", 6.2, {"QUALITY_SPINNER": 0.60}, False),
        ("Sarthak Ranjan", "India", "BATTER", "RETAINED", 5.6, {"ANCHOR_TOP": 0.50}, False),
        ("Saurabh Dubey", "India", "BOWLER", "RETAINED", 5.7, {"PP_PACER": 0.52}, False),
        ("Sunil Narine", "West Indies", "ALL_ROUNDER", "RETAINED", 9.4, {"QUALITY_SPINNER": 0.96, "SPIN_AR": 0.94, "PP_OPENER": 0.86}, True),
        ("Cameron Green", "Australia", "ALL_ROUNDER", "RETAINED", 8.9, {"PACE_AR": 0.92, "SPIN_BASHER_MID": 0.82, "FINISHER": 0.76}, False),
        ("Rovman Powell", "West Indies", "BATTER", "RETAINED", 7.9, {"FINISHER": 0.86, "SPIN_BASHER_MID": 0.64}, False),
        ("Finn Allen", "New Zealand", "WICKETKEEPER", "RETAINED", 8.0, {"PP_OPENER": 0.88, "WK_BATTER": 0.70}, False),
        ("Tim Seifert", "New Zealand", "WICKETKEEPER", "RETAINED", 7.6, {"WK_BATTER": 0.80, "PP_OPENER": 0.74}, False),
    ],
    "SRH": [
        ("Abhishek Sharma", "India", "ALL_ROUNDER", "RETAINED", 9.1, {"PP_OPENER": 0.96, "SPIN_BASHER_MID": 0.86, "SPIN_AR": 0.45}, False),
        ("Nitish Kumar Reddy", "India", "ALL_ROUNDER", "RETAINED", 8.4, {"PACE_AR": 0.82, "SPIN_BASHER_MID": 0.80, "FINISHER": 0.70}, False),
        ("Ishan Kishan", "India", "WICKETKEEPER", "RETAINED", 8.5, {"WK_BATTER": 0.86, "PP_OPENER": 0.86}, False),
        ("T. Natarajan", "India", "BOWLER", "TRADED_IN", 8.2, {"DEATH_PACER": 0.88, "PP_PACER": 0.62}, False),
        ("Aniket Verma", "India", "BATTER", "RETAINED", 7.5, {"SPIN_BASHER_MID": 0.78, "FINISHER": 0.72}, False),
        ("Harsh Dubey", "India", "ALL_ROUNDER", "RETAINED", 7.0, {"SPIN_AR": 0.72, "QUALITY_SPINNER": 0.66}, False),
        ("Praful Hinge", "India", "BOWLER", "RETAINED", 5.8, {"PP_PACER": 0.54}, False),
        ("Sakib Hussain", "India", "BOWLER", "RETAINED", 6.1, {"DEATH_PACER": 0.58, "PP_PACER": 0.52}, False),
        ("Salil Arora", "India", "WICKETKEEPER", "RETAINED", 6.0, {"WK_BATTER": 0.56}, False),
        ("Shivang Kumar", "India", "ALL_ROUNDER", "RETAINED", 5.7, {"SPIN_AR": 0.50}, False),
        ("Smaran Ravichandran", "India", "BATTER", "RETAINED", 6.8, {"ANCHOR_TOP": 0.68, "SPIN_BASHER_MID": 0.60}, False),
        ("Krains Fuletra", "India", "BOWLER", "RETAINED", 5.8, {"QUALITY_SPINNER": 0.54}, False),
        ("Khaleel Ahmed", "India", "BOWLER", "TRADED_IN", 8.1, {"PP_PACER": 0.86, "DEATH_PACER": 0.64}, False),
        ("Pat Cummins", "Australia", "BOWLER", "RETAINED", 9.0, {"PP_PACER": 0.84, "DEATH_PACER": 0.84}, True),
        ("Heinrich Klaasen", "South Africa", "WICKETKEEPER", "RETAINED", 9.4, {"SPIN_BASHER_MID": 0.98, "FINISHER": 0.94, "WK_BATTER": 0.88}, False),
        ("Brydon Carse", "England", "ALL_ROUNDER", "RETAINED", 7.7, {"PACE_AR": 0.76, "DEATH_PACER": 0.66}, False),
        ("Eshan Malinga", "Sri Lanka", "BOWLER", "RETAINED", 7.5, {"DEATH_PACER": 0.80, "PP_PACER": 0.62}, False),
        ("Nathan Ellis", "Australia", "BOWLER", "TRADED_IN", 8.4, {"DEATH_PACER": 0.90, "PP_PACER": 0.66}, False),
    ],
    "RR": [
        ("Riyan Parag", "India", "ALL_ROUNDER", "RETAINED", 8.5, {"SPIN_BASHER_MID": 0.86, "FINISHER": 0.76, "SPIN_AR": 0.52}, True),
        ("Yashasvi Jaiswal", "India", "BATTER", "RETAINED", 9.4, {"PP_OPENER": 0.98, "ANCHOR_TOP": 0.80}, False),
        ("Vaibhav Sooryavanshi", "India", "BATTER", "RETAINED", 7.8, {"PP_OPENER": 0.84}, False),
        ("Dhruv Jurel", "India", "WICKETKEEPER", "RETAINED", 8.2, {"WK_BATTER": 0.86, "FINISHER": 0.80}, False),
        ("Ravindra Jadeja", "India", "ALL_ROUNDER", "TRADED_IN", 8.7, {"SPIN_AR": 0.92, "QUALITY_SPINNER": 0.82, "FINISHER": 0.76}, False),
        ("Jofra Archer", "England", "BOWLER", "RETAINED", 8.9, {"PP_PACER": 0.92, "DEATH_PACER": 0.88}, False),
        ("Mohammed Shami", "India", "BOWLER", "TRADED_IN", 8.5, {"PP_PACER": 0.92, "DEATH_PACER": 0.72}, False),
        ("Ravi Bishnoi", "India", "BOWLER", "RETAINED", 8.4, {"QUALITY_SPINNER": 0.88}, False),
        ("Sandeep Sharma", "India", "BOWLER", "RETAINED", 8.2, {"DEATH_PACER": 0.86, "PP_PACER": 0.78}, False),
        ("Nandre Burger", "South Africa", "BOWLER", "RETAINED", 7.8, {"PP_PACER": 0.82, "DEATH_PACER": 0.66}, False),
        ("Dasun Shanaka", "Sri Lanka", "ALL_ROUNDER", "RETAINED", 7.2, {"PACE_AR": 0.70, "FINISHER": 0.72}, False),
        ("Donovan Ferreira", "South Africa", "WICKETKEEPER", "RETAINED", 7.4, {"FINISHER": 0.78, "WK_BATTER": 0.68}, False),
        ("Sushant Mishra", "India", "BOWLER", "RETAINED", 6.1, {"PP_PACER": 0.58}, False),
        ("Shubham Dubey", "India", "BATTER", "RETAINED", 6.9, {"FINISHER": 0.72, "SPIN_BASHER_MID": 0.62}, False),
        ("Manimaran Siddharth", "India", "BOWLER", "TRADED_IN", 6.7, {"QUALITY_SPINNER": 0.68}, False),
        ("Aman Rao Perala", "India", "BATTER", "RETAINED", 5.6, {"ANCHOR_TOP": 0.50}, False),
        ("Brijesh Sharma", "India", "BOWLER", "RETAINED", 5.7, {"PP_PACER": 0.52}, False),
        ("Lhuan-dre Pretorius", "South Africa", "WICKETKEEPER", "RETAINED", 7.6, {"PP_OPENER": 0.80, "WK_BATTER": 0.72}, False),
        ("Yash Raj Punja", "India", "BOWLER", "RETAINED", 5.8, {"QUALITY_SPINNER": 0.54}, False),
    ],
    "DC": [
        ("Rishabh Pant", "India", "WICKETKEEPER", "TRADED_IN", 9.1, {"WK_BATTER": 0.94, "SPIN_BASHER_MID": 0.88, "FINISHER": 0.84}, True),
        ("KL Rahul", "India", "WICKETKEEPER", "RETAINED", 8.9, {"ANCHOR_TOP": 0.92, "PP_OPENER": 0.82, "WK_BATTER": 0.84}, False),
        ("Axar Patel", "India", "ALL_ROUNDER", "RETAINED", 9.0, {"SPIN_AR": 0.96, "QUALITY_SPINNER": 0.86, "SPIN_BASHER_MID": 0.72}, False),
        ("Tristan Stubbs", "South Africa", "BATTER", "RETAINED", 8.8, {"FINISHER": 0.94, "SPIN_BASHER_MID": 0.84}, False),
        ("David Miller", "South Africa", "BATTER", "RETAINED", 8.4, {"FINISHER": 0.90, "SPIN_BASHER_MID": 0.74}, False),
        ("Prithvi Shaw", "India", "BATTER", "RETAINED", 7.4, {"PP_OPENER": 0.78}, False),
        ("Mukesh Kumar", "India", "BOWLER", "RETAINED", 7.9, {"DEATH_PACER": 0.82, "PP_PACER": 0.72}, False),
        ("Ashutosh Sharma", "India", "BATTER", "RETAINED", 8.1, {"FINISHER": 0.88}, False),
        ("Sameer Rizvi", "India", "BATTER", "RETAINED", 7.1, {"SPIN_BASHER_MID": 0.74, "FINISHER": 0.66}, False),
        ("Kyle Jamieson", "New Zealand", "BOWLER", "RETAINED", 7.7, {"PP_PACER": 0.80, "PACE_AR": 0.52}, False),
        ("Lungi Ngidi", "South Africa", "BOWLER", "RETAINED", 7.8, {"PP_PACER": 0.78, "DEATH_PACER": 0.72}, False),
        ("Auqib Dar", "India", "BOWLER", "RETAINED", 6.3, {"PP_PACER": 0.60}, False),
        ("Madhav Tiwari", "India", "ALL_ROUNDER", "RETAINED", 6.0, {"PACE_AR": 0.54}, False),
        ("Tripurana Vijay", "India", "ALL_ROUNDER", "RETAINED", 6.0, {"SPIN_AR": 0.54}, False),
        ("Vipraj Nigam", "India", "ALL_ROUNDER", "RETAINED", 7.6, {"QUALITY_SPINNER": 0.78, "SPIN_AR": 0.72}, False),
        ("Zeeshan Ansari", "India", "BOWLER", "TRADED_IN", 7.4, {"QUALITY_SPINNER": 0.76}, False),
    ],
    "PBKS": [
        ("Shreyas Iyer", "India", "BATTER", "RETAINED", 9.0, {"ANCHOR_TOP": 0.90, "SPIN_BASHER_MID": 0.88}, True),
        ("Hardik Pandya", "India", "ALL_ROUNDER", "TRADED_IN", 9.3, {"PACE_AR": 0.96, "FINISHER": 0.90, "DEATH_PACER": 0.72}, False),
        ("Yuzvendra Chahal", "India", "BOWLER", "RETAINED", 8.9, {"QUALITY_SPINNER": 0.94}, False),
        ("Marcus Stoinis", "Australia", "ALL_ROUNDER", "RETAINED", 8.3, {"PACE_AR": 0.82, "FINISHER": 0.82, "SPIN_BASHER_MID": 0.72}, False),
        ("Marco Jansen", "South Africa", "ALL_ROUNDER", "RETAINED", 8.4, {"PP_PACER": 0.88, "PACE_AR": 0.82, "DEATH_PACER": 0.72}, False),
        ("Shashank Singh", "India", "BATTER", "RETAINED", 8.3, {"FINISHER": 0.88, "SPIN_BASHER_MID": 0.76}, False),
        ("Ben Dwarshuis", "Australia", "BOWLER", "RETAINED", 7.6, {"PP_PACER": 0.78, "DEATH_PACER": 0.74}, False),
        ("Prabhsimran Singh", "India", "WICKETKEEPER", "RETAINED", 8.2, {"PP_OPENER": 0.86, "WK_BATTER": 0.80}, False),
        ("Priyansh Arya", "India", "BATTER", "RETAINED", 8.0, {"PP_OPENER": 0.86}, False),
        ("Cooper Connolly", "Australia", "ALL_ROUNDER", "RETAINED", 7.5, {"SPIN_AR": 0.74, "SPIN_BASHER_MID": 0.70}, False),
        ("Azmatullah Omarzai", "Afghanistan", "ALL_ROUNDER", "RETAINED", 7.9, {"PACE_AR": 0.80, "PP_PACER": 0.70}, False),
        ("Vyshak Vijaykumar", "India", "BOWLER", "RETAINED", 7.5, {"DEATH_PACER": 0.78, "PP_PACER": 0.64}, False),
        ("Yash Thakur", "India", "BOWLER", "RETAINED", 7.3, {"DEATH_PACER": 0.76, "PP_PACER": 0.60}, False),
        ("Harpreet Brar", "India", "ALL_ROUNDER", "RETAINED", 7.7, {"SPIN_AR": 0.78, "QUALITY_SPINNER": 0.76}, False),
        ("Vishnu Vinod", "India", "WICKETKEEPER", "RETAINED", 6.8, {"WK_BATTER": 0.68, "FINISHER": 0.62}, False),
        ("Xavier Bartlett", "Australia", "BOWLER", "RETAINED", 7.7, {"PP_PACER": 0.82, "DEATH_PACER": 0.62}, False),
        ("Harnoor Pannu", "India", "BATTER", "RETAINED", 6.1, {"PP_OPENER": 0.58}, False),
        ("Musheer Khan", "India", "ALL_ROUNDER", "RETAINED", 6.8, {"SPIN_AR": 0.66, "ANCHOR_TOP": 0.64}, False),
        ("Gurnoor Singh Brar", "India", "BOWLER", "TRADED_IN", 6.3, {"PP_PACER": 0.60}, False),
    ],
    "GT": [
        ("Shubman Gill", "India", "BATTER", "RETAINED", 9.2, {"PP_OPENER": 0.92, "ANCHOR_TOP": 0.96}, True),
        ("Sai Sudharsan", "India", "BATTER", "RETAINED", 9.0, {"ANCHOR_TOP": 0.94, "PP_OPENER": 0.88}, False),
        ("Jos Buttler", "England", "WICKETKEEPER", "RETAINED", 9.2, {"PP_OPENER": 0.94, "WK_BATTER": 0.92, "SPIN_BASHER_MID": 0.82}, False),
        ("Rashid Khan", "Afghanistan", "ALL_ROUNDER", "RETAINED", 9.5, {"QUALITY_SPINNER": 0.98, "SPIN_AR": 0.88}, False),
        ("Kagiso Rabada", "South Africa", "BOWLER", "RETAINED", 8.8, {"PP_PACER": 0.88, "DEATH_PACER": 0.86}, False),
        ("Mohammed Siraj", "India", "BOWLER", "RETAINED", 8.6, {"PP_PACER": 0.90, "DEATH_PACER": 0.76}, False),
        ("Rahul Tewatia", "India", "ALL_ROUNDER", "RETAINED", 8.0, {"FINISHER": 0.88, "SPIN_AR": 0.55}, False),
        ("R. Sai Kishore", "India", "BOWLER", "RETAINED", 8.2, {"QUALITY_SPINNER": 0.86, "SPIN_AR": 0.52}, False),
        ("Washington Sundar", "India", "ALL_ROUNDER", "RETAINED", 8.1, {"SPIN_AR": 0.84, "QUALITY_SPINNER": 0.78}, False),
        ("Prasidh Krishna", "India", "BOWLER", "RETAINED", 8.5, {"PP_PACER": 0.86, "DEATH_PACER": 0.84}, False),
        ("Harshal Patel", "India", "BOWLER", "TRADED_IN", 8.3, {"DEATH_PACER": 0.88, "PACE_AR": 0.45}, False),
        ("Tom Banton", "England", "WICKETKEEPER", "RETAINED", 7.5, {"WK_BATTER": 0.74, "PP_OPENER": 0.76}, False),
        ("Glenn Phillips", "New Zealand", "ALL_ROUNDER", "RETAINED", 8.3, {"FINISHER": 0.86, "SPIN_BASHER_MID": 0.82, "SPIN_AR": 0.55}, False),
        ("Anuj Rawat", "India", "WICKETKEEPER", "RETAINED", 6.8, {"WK_BATTER": 0.68}, False),
        ("Kumar Kushagra", "India", "WICKETKEEPER", "RETAINED", 6.6, {"WK_BATTER": 0.64, "FINISHER": 0.58}, False),
        ("Jayant Yadav", "India", "ALL_ROUNDER", "RETAINED", 6.4, {"SPIN_AR": 0.62, "QUALITY_SPINNER": 0.60}, False),
        ("Manav Suthar", "India", "BOWLER", "RETAINED", 6.8, {"QUALITY_SPINNER": 0.68}, False),
        ("Suryansh Shedge", "India", "ALL_ROUNDER", "TRADED_IN", 6.9, {"PACE_AR": 0.68, "FINISHER": 0.68}, False),
        ("Ashok Sharma", "India", "BOWLER", "RETAINED", 6.2, {"DEATH_PACER": 0.58, "PP_PACER": 0.56}, False),
        ("Mohammed Arshad Khan", "India", "ALL_ROUNDER", "RETAINED", 7.1, {"PP_PACER": 0.72, "PACE_AR": 0.64}, False),
        ("Nishant Sindhu", "India", "ALL_ROUNDER", "RETAINED", 6.7, {"SPIN_AR": 0.66}, False),
        ("Jason Holder", "West Indies", "ALL_ROUNDER", "RETAINED", 7.8, {"PACE_AR": 0.78, "DEATH_PACER": 0.68}, False),
    ],
    "LSG": [
        ("Nicholas Pooran", "West Indies", "WICKETKEEPER", "RETAINED", 9.5, {"SPIN_BASHER_MID": 0.98, "FINISHER": 0.96, "WK_BATTER": 0.90}, True),
        ("Mitchell Marsh", "Australia", "ALL_ROUNDER", "RETAINED", 8.7, {"PP_OPENER": 0.90, "SPIN_BASHER_MID": 0.82, "PACE_AR": 0.58}, False),
        ("Aiden Markram", "South Africa", "ALL_ROUNDER", "RETAINED", 8.4, {"PP_OPENER": 0.82, "ANCHOR_TOP": 0.86, "SPIN_AR": 0.58}, False),
        ("Josh Inglis", "Australia", "WICKETKEEPER", "RETAINED", 8.4, {"WK_BATTER": 0.86, "SPIN_BASHER_MID": 0.80, "PP_OPENER": 0.74}, False),
        ("Ayush Badoni", "India", "BATTER", "RETAINED", 7.9, {"FINISHER": 0.80, "SPIN_BASHER_MID": 0.76}, False),
        ("Kuldeep Yadav", "India", "BOWLER", "TRADED_IN", 9.2, {"QUALITY_SPINNER": 0.96}, False),
        ("Sam Curran", "England", "ALL_ROUNDER", "TRADED_IN", 8.3, {"PACE_AR": 0.86, "DEATH_PACER": 0.76, "FINISHER": 0.70}, False),
        ("Mayank Yadav", "India", "BOWLER", "RETAINED", 8.3, {"PP_PACER": 0.84, "DEATH_PACER": 0.82}, False),
        ("Mohsin Khan", "India", "BOWLER", "RETAINED", 7.9, {"PP_PACER": 0.82, "DEATH_PACER": 0.76}, False),
        ("Shahbaz Ahmed", "India", "ALL_ROUNDER", "RETAINED", 7.6, {"SPIN_AR": 0.78, "QUALITY_SPINNER": 0.70}, False),
        ("Abdul Samad", "India", "BATTER", "RETAINED", 7.7, {"FINISHER": 0.84}, False),
        ("Digvesh Rathi", "India", "BOWLER", "RETAINED", 7.9, {"QUALITY_SPINNER": 0.82}, False),
        ("Arshin Kulkarni", "India", "ALL_ROUNDER", "RETAINED", 6.5, {"PACE_AR": 0.62, "PP_OPENER": 0.60}, False),
        ("Arjun Tendulkar", "India", "ALL_ROUNDER", "RETAINED", 6.2, {"PP_PACER": 0.60, "PACE_AR": 0.50}, False),
        ("Mukul Choudhary", "India", "WICKETKEEPER", "RETAINED", 5.8, {"WK_BATTER": 0.54}, False),
        ("Prince Yadav", "India", "BOWLER", "RETAINED", 6.8, {"DEATH_PACER": 0.68, "PP_PACER": 0.64}, False),
        ("Akash Singh", "India", "BOWLER", "RETAINED", 6.8, {"PP_PACER": 0.70}, False),
        ("Akshat Raghuwanshi", "India", "BATTER", "RETAINED", 5.9, {"ANCHOR_TOP": 0.54}, False),
    ],
}

ARCHETYPES = [
    "PP_OPENER",
    "ANCHOR_TOP",
    "SPIN_BASHER_MID",
    "FINISHER",
    "WK_BATTER",
    "PACE_AR",
    "SPIN_AR",
    "PP_PACER",
    "DEATH_PACER",
    "QUALITY_SPINNER",
]


def compute_data_driven_coverage(players: list[dict]) -> dict[str, float]:
    """Compute starter-weighted archetype coverage from actual retained players.

    Uses diminishing depth weights (1.0 for best specialist, 0.55 for 2nd, 0.25 for 3rd+)
    so a team with 4 bench backups doesn't mask the lack of an IPL-starter-grade option.
    """
    coverage: dict[str, float] = {}
    for arch in ARCHETYPES:
        contribs = []
        for p in players:
            w = p["tactical_archetypes"].get(arch, 0.0)
            if w > 0:
                q_scale = 0.65 + 0.35 * (p["vorp_overall"] / 10.0)
                contribs.append(w * q_scale)
        contribs.sort(reverse=True)
        total = 0.0
        for idx, val in enumerate(contribs):
            depth_factor = 1.0 if idx == 0 else (0.60 if idx == 1 else (0.28 if idx == 2 else 0.12))
            total += val * depth_factor
        coverage[arch] = round(total, 3)
    return coverage


def main() -> None:
    data_dir = Path(__file__).parent
    franchises_path = data_dir / "franchises_2027.json"
    retained_path = data_dir / "retained_squads_2027.json"

    franchises = json.loads(franchises_path.read_text(encoding="utf-8"))
    f_by_code = {f["code"]: f for f in franchises}

    retained_json: dict[str, list[dict]] = {}
    total_rem = 0
    total_open = 0
    total_open_os = 0
    total_retained = 0

    for code, roster in RAW_SQUADS.items():
        players_out = []
        ind_cnt = 0
        os_cnt = 0
        for name, country, role, acq, vorp, archs, is_cap in roster:
            is_os = country != "India"
            if is_os:
                os_cnt += 1
            else:
                ind_cnt += 1
            players_out.append(
                {
                    "full_name": name,
                    "nationality": country,
                    "is_overseas": is_os,
                    "primary_role": role,
                    "acquisition_type": acq,
                    "is_captain": is_cap,
                    "vorp_overall": vorp,
                    "tactical_archetypes": archs,
                }
            )
        retained_json[code] = players_out

        rem_purse = OFFICIAL_REMAINING_PURSE_LAKHS[code]
        f = f_by_code[code]
        f["remaining_purse_lakhs"] = rem_purse
        f["retained_spend_lakhs"] = PURSE_CAP_LAKHS - rem_purse
        f["retained_indian_count"] = ind_cnt
        f["retained_overseas_count"] = os_cnt
        f["retained_archetype_coverage"] = compute_data_driven_coverage(players_out)

        total_rem += rem_purse
        total_open += 25 - (ind_cnt + os_cnt)
        total_open_os += 8 - os_cnt
        total_retained += ind_cnt + os_cnt

    assert total_rem == 29560, f"Expected 29560L combined purse, got {total_rem}L"
    assert total_open == 66, f"Expected 66 open slots, got {total_open}"
    assert total_open_os == 25, f"Expected 25 open OS slots, got {total_open_os}"
    assert total_retained == 184, f"Expected 184 retained players, got {total_retained}"

    retained_path.write_text(json.dumps(retained_json, indent=2) + "\n", encoding="utf-8")
    franchises_path.write_text(json.dumps(franchises, indent=2) + "\n", encoding="utf-8")

    print(
        f"Wrote {total_retained} official retained players -> {retained_path}\n"
        f"Synced {len(franchises)} franchises -> {franchises_path} "
        f"(purse={total_rem}L, open_slots={total_open}, open_os={total_open_os})"
    )


if __name__ == "__main__":
    main()
