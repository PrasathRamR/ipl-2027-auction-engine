"""Import the official TATA IPL 2027 Auction List (3.12.26 — 282 players, 39 sets).

Parses all 282 official rows from the BCCI auction list into
`players_2027_shortlist.csv`, deriving realistic tactical archetype weights and
initial analytics features from each player's official specialism, batting/bowling
style, international & IPL caps, 2026 IPL appearances, age, and reserve price.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

RAW_OFFICIAL_LINES = """
1 1 BA1 Bevon Jacobs New Zealand 06/05/2002 24 BATTER RHB RIGHT ARM Medium Fast 16 0 Capped 200 Jacobs
2 1 BA1 Daryl Mitchell New Zealand 20/05/1991 35 BATTER RHB RIGHT ARM Medium Fast 41 65 109 15 Capped 200 Mitchell
3 1 BA1 Jake Fraser-McGurk Australia 11/04/2002 24 BATTER RHB 7 12 15 Capped 200 Fraser-McGurk
4 1 BA1 Karun Nair India KSCA 06/12/1991 35 BATTER RHB RIGHT ARM Off Spin 10 2 86 DC 2 Capped 75 Nair
5 1 BA1 Pathum Nissanka Sri Lanka 18/05/1998 28 BATTER RHB 19 82 97 10 DC 10 Capped 75 Nissanka
6 1 BA1 Shimron Hetmyer West Indies 26/12/1996 30 BATTER LHB 16 59 90 94 RR 8 Capped 200 Hetmyer
7 1 BA1 Sineth Jayawardena Sri Lanka 25/12/2004 22 BATTER LHB RIGHT ARM Off Spin 4 Capped 75 Jayawardena
8 2 AL1 Ben Stokes England 04/06/1991 35 ALL-ROUNDER LHB RIGHT ARM Medium Fast 122 114 43 45 Capped 200 Stokes
9 2 AL1 Deepak Hooda India RCA 19/04/1995 31 ALL-ROUNDER RHB RIGHT ARM Off Spin 10 21 125 Capped 75 Hooda
10 2 AL1 Dian Forrester South Africa 07/06/2000 26 ALL-ROUNDER LHB RIGHT ARM Medium Fast 5 0 CSK 0 Capped 75 Forrester
11 2 AL1 Duan Jansen South Africa 01/05/2000 26 ALL-ROUNDER RHB LEFT ARM Fast Medium 4 4 1 Capped 100 Jansen
12 2 AL1 Nathan Smith New Zealand 15/07/1998 28 ALL-ROUNDER RHB RIGHT ARM Fast Medium 10 24 6 Capped 100 Smith
13 2 AL1 Rachin Ravindra New Zealand 18/11/1999 27 ALL-ROUNDER LHB LEFT ARM Slow Orthodox 26 39 52 18 KKR 0 Capped 200 Ravindra
14 2 AL1 Shamar Springer West Indies 26/11/1997 29 ALL-ROUNDER RHB RIGHT ARM Fast Medium 3 12 Capped 75 Springer
15 2 AL1 Wanindu Hasaranga Sri Lanka 29/07/1997 29 ALL-ROUNDER RHB RIGHT ARM Leg Spin 4 71 101 37 LSG 0 Capped 200 Hasaranga
16 3 WK1 Connor Esterhuizen South Africa 31/05/2001 25 WICKETKEEPER RHB 3 10 0 GT 0 Capped 75 Esterhuizen
17 3 WK1 Kusal Mendis Sri Lanka 02/02/1995 32 WICKETKEEPER RHB 77 164 112 1 Capped 100 Mendis
18 3 WK1 Rahul Tripathi India MACA 02/03/1991 36 WICKETKEEPER RHB 5 102 KKR 0 Capped 75 Tripathi
19 3 WK1 Shai Hope West Indies 10/11/1993 33 WICKETKEEPER RHB 49 158 75 9 Capped 200 Hope
20 4 FA1 Akash Deep India CAB 15/12/1996 30 BOWLER RHB RIGHT ARM Fast 12 14 KKR 0 Capped 100 Deep
21 4 FA1 Anrich Nortje South Africa 16/11/1993 33 BOWLER RHB RIGHT ARM Fast 22 22 47 49 LSG 1 Capped 200 Nortje
22 4 FA1 Avesh Khan India MPCA 13/12/1996 30 BOWLER RHB RIGHT ARM Fast 8 25 83 LSG 7 Capped 200 Khan
23 4 FA1 Deepak Chahar India RCA 07/08/1992 34 BOWLER RHB RIGHT ARM Fast 13 25 103 MI 8 Capped 200 Chahar
24 4 FA1 Jaydev Unadkat India SCA 18/10/1991 35 BOWLER RHB LEFT ARM Fast Medium 4 8 10 116 SRH 4 Capped 100 Unadkat
25 4 FA1 Matheesha Pathirana Sri Lanka 18/12/2002 24 BOWLER RHB RIGHT ARM Fast 12 28 33 KKR 1 Capped 200 Pathirana
26 4 FA1 Trent Boult New Zealand 22/07/1989 37 BOWLER RHB LEFT ARM Fast 78 114 61 125 MI 5 Capped 200 Boult
27 4 FA1 Tushar Deshpande India MCA 15/05/1995 31 BOWLER LHB RIGHT ARM Fast 2 53 RR 7 Capped 100 Deshpande
28 5 SP1 Allah Mohammad Ghazanfar Afghanistan 20/03/2006 21 BOWLER RHB RIGHT ARM Off Spin 1 24 5 11 MI 11 Capped 150 Ghazanfar
29 5 SP1 Arab Gul Afghanistan 01/09/2005 21 BOWLER RHB RIGHT ARM Leg Spin 2 Capped 75 Gul
30 5 SP1 Maheesh Theekshana Sri Lanka 01/08/2000 26 BOWLER RHB RIGHT ARM Off Spin 2 62 89 38 Capped 100 Theekshana
31 5 SP1 Mujeeb Ur Rahman Afghanistan 28/03/2001 26 BOWLER RHB RIGHT ARM Off Spin 1 75 70 20 Capped 200 Ur Rahman
32 6 UBA1 Himmat Singh India DDCA 08/11/1996 30 BATTER RHB RIGHT ARM Off Spin 9 LSG 6 Uncapped 30 Singh
33 6 UBA1 Mahipal Lomror India RCA 16/11/1999 27 BATTER LHB LEFT ARM Slow Orthodox 40 MI 0 Uncapped 40 Lomror
34 6 UBA1 Nitish Rana India DDCA 27/12/1993 33 BATTER LHB RIGHT ARM Off Spin 129 DC 9 Uncapped 50 Rana
35 6 UBA1 Pukhraj Mann India HPCA 07/06/2001 25 BATTER LHB RIGHT ARM Off Spin Uncapped 30 Mann
36 6 UBA1 Sahil Parakh India MACA 07/06/2007 19 BATTER LHB RIGHT ARM Off Spin 4 DC 4 Uncapped 30 Parakh
37 6 UBA1 Shahrukh Khan India TNCA 27/05/1995 31 BATTER RHB RIGHT ARM Off Spin 65 GT 9 Uncapped 30 Khan
38 6 UBA1 Uday Saharan India PCA 08/09/2004 22 BATTER RHB RIGHT ARM Off Spin Uncapped 30 Saharan
39 6 UBA1 Yash Dhull India DDCA 11/11/2002 24 BATTER RHB RIGHT ARM Off Spin 4 Uncapped 30 Dhull
40 7 UAL1 Khilan Patel India GUCA 26/11/2006 20 ALL-ROUNDER LHB LEFT ARM Slow Orthodox Uncapped 30 Patel
41 7 UAL1 Krish Bhagat India PCA 06/11/2004 22 ALL-ROUNDER RHB RIGHT ARM Fast Medium 3 MI 3 Uncapped 30 Bhagat
42 7 UAL1 M Hemanth Reddy India ACA 28/10/2002 24 ALL-ROUNDER RHB RIGHT ARM Leg Spin Uncapped 30 Reddy
43 7 UAL1 Manvanth Kumar India KSCA 11/01/2004 23 ALL-ROUNDER LHB RIGHT ARM Medium Fast 0 Uncapped 30 Kumar
44 7 UAL1 Nehal Wadhera India HPCA 04/09/2000 26 ALL-ROUNDER LHB RIGHT ARM Leg Spin 44 PBKS 8 Uncapped 30 Wadhera
45 7 UAL1 Prashant Veer India UPCA 24/11/2005 21 ALL-ROUNDER LHB LEFT ARM Slow Orthodox 6 CSK 6 Uncapped 30 Veer
46 7 UAL1 Sukhdeep Singh Bajwa India PCA 11/11/2000 26 ALL-ROUNDER RHB RIGHT ARM Fast Medium Uncapped 30 Bajwa
47 7 UAL1 Vikalp Tiwari India CSCSCA 24/09/2009 17 ALL-ROUNDER LHB LEFT ARM Slow Orthodox Uncapped 30 Tiwari
48 8 UWK1 Abishek Porel India CAB 17/10/2002 24 WICKETKEEPER LHB RIGHT ARM Off Spin 35 DC 4 Uncapped 40 Porel
49 8 UWK1 Bipin Saurabh India BICA 20/11/1999 27 WICKETKEEPER RHB Uncapped 30 Saurabh
50 8 UWK1 Mohammed Azharuddeen India KCA 22/03/1994 33 WICKETKEEPER RHB 0 Uncapped 30 Azharuddeen
51 8 UWK1 Ravi Singh India RSPB 25/05/2001 25 WICKETKEEPER LHB 1 RR 1 Uncapped 30 Singh
52 8 UWK1 SDNV Prasad India ACA 01/11/2003 23 WICKETKEEPER LHB Uncapped 30 Prasad
53 8 UWK1 Siddharth Joon India DDCA 11/08/2006 20 WICKETKEEPER LHB Uncapped 30 Joon
54 8 UWK1 Tejasvi Dahiya India DDCA 18/04/2002 24 WICKETKEEPER RHB RIGHT ARM Off Spin 2 KKR 2 Uncapped 30 Dahiya
55 8 UWK1 Yash Dalal India HCA 20/07/2005 21 WICKETKEEPER RHB Uncapped 30 Dalal
56 9 UFA1 Abhilash Shetty India KSCA 06/06/1998 28 BOWLER LHB LEFT ARM Fast Uncapped 30 Shetty
57 9 UFA1 Mohammed Izhar India BICA 01/01/2004 23 BOWLER RHB LEFT ARM Fast Uncapped 30 Izhar
58 9 UFA1 Money Grewal India DDCA 04/10/2000 26 BOWLER RHB RIGHT ARM Fast Uncapped 30 Grewal
59 9 UFA1 Naman Tiwari India UPCA 08/11/2005 21 BOWLER LHB LEFT ARM Fast 0 LSG 0 Uncapped 30 Tiwari
60 9 UFA1 Onkar Tarmale India MCA 22/08/2002 24 BOWLER RHB RIGHT ARM Fast 0 SRH 0 Uncapped 30 Tarmale
61 9 UFA1 Pratyush Kumar India JSCA 10/09/2007 19 BOWLER RHB RIGHT ARM Fast Uncapped 30 Kumar
62 9 UFA1 Raj Limbani India BCA 02/02/2005 22 BOWLER LHB RIGHT ARM Fast Uncapped 30 Limbani
63 9 UFA1 Satyanarayana Raju India ACA 10/07/1999 27 BOWLER RHB RIGHT ARM Medium Fast 2 Uncapped 30 Raju
64 10 USP1 Badal Rawat India CAP 10/01/2009 18 BOWLER RHB LEFT ARM Unorthodox Uncapped 30 Rawat
65 10 USP1 Bailapudi Yeswanth India ACA 19/03/2005 22 BOWLER RHB RIGHT ARM Leg Spin Uncapped 30 Yeswanth
66 10 USP1 Gurdeep Singh Sodhi India VCA 23/11/2000 26 BOWLER RHB RIGHT ARM Leg Spin Uncapped 30 Sodhi
67 10 USP1 Kartik Chadha India PCA 08/01/2004 23 BOWLER LHB RIGHT ARM Leg Spin Uncapped 30 Chadha
68 10 USP1 Kumar Kartikeya India MPCA 26/12/1997 29 BOWLER RHB LEFT ARM Slow Orthodox 16 Uncapped 30 Kartikeya
69 10 USP1 Mayank Markande India PCA 11/11/1997 29 BOWLER RHB RIGHT ARM Leg Spin 40 MI 3 Uncapped 30 Markande
70 10 USP1 Satvik Deswal India CAP 23/03/2007 20 BOWLER RHB LEFT ARM Unorthodox 0 RCB 0 Uncapped 30 Deswal
71 10 USP1 Shivam Shukla India MPCA 11/12/1995 31 BOWLER RHB RIGHT ARM Leg Spin 0 Uncapped 30 Shukla
72 11 AL2 Dan Lawrence England 12/07/1997 29 ALL-ROUNDER RHB RIGHT ARM Off Spin 17 Capped 200 Lawrence
73 11 AL2 James Coles England 02/04/2004 22 ALL-ROUNDER RHB LEFT ARM Slow Orthodox 4 Capped 75 Coles
74 11 AL2 Keemo Paul West Indies 21/02/1998 29 ALL-ROUNDER RHB RIGHT ARM Fast Medium 3 33 26 8 Capped 150 Paul
75 11 AL2 Michael Bracewell New Zealand 14/02/1991 36 ALL-ROUNDER LHB RIGHT ARM Off Spin 10 50 52 5 Capped 200 Bracewell
76 11 AL2 Nikhil Chaudhary Australia 04/05/1996 30 ALL-ROUNDER RHB RIGHT ARM Leg Spin 8 Capped 100 Chaudhary
77 11 AL2 Tom Curran England 12/03/1995 32 ALL-ROUNDER RHB RIGHT ARM Fast 2 28 30 13 Capped 200 Curran
78 11 AL2 Wiaan Mulder South Africa 19/02/1998 29 ALL-ROUNDER RHB RIGHT ARM Medium Fast 29 30 15 1 Capped 200 Mulder
79 11 AL2 Will Sutherland Australia 27/10/1999 27 ALL-ROUNDER RHB RIGHT ARM Fast 2 Capped 75 Sutherland
80 12 FA2 Kuldeep Sen India MPCA 22/10/1996 30 BOWLER RHB RIGHT ARM Fast 1 12 RR 0 Capped 75 Sen
81 12 FA2 Mahli Beardman Australia 31/08/2005 21 BOWLER RHB RIGHT ARM Fast 2 1 Capped 200 Beardman
82 12 FA2 Riley Meredith Australia 21/06/1996 30 BOWLER RHB RIGHT ARM Fast 4 11 18 Capped 150 Meredith
83 12 FA2 Shamar Joseph West Indies 31/08/1999 27 BOWLER LHB RIGHT ARM Fast 17 10 30 1 Capped 75 Joseph
84 12 FA2 Shivam Mavi India UPCA 26/11/1998 28 BOWLER RHB RIGHT ARM Fast Medium 6 32 SRH 0 Capped 75 Mavi
85 12 FA2 Sonny Baker England 13/03/2003 24 BOWLER RHB RIGHT ARM Fast 1 6 4 Capped 200 Baker
86 12 FA2 Spencer Johnson Australia 16/12/1995 31 BOWLER LHB LEFT ARM Fast 10 13 12 CSK 3 Capped 200 Johnson
87 12 FA2 Umran Malik India JKCA 22/11/1999 27 BOWLER RHB RIGHT ARM Fast 10 8 26 KKR 0 Capped 75 Malik
88 13 UBA2 Aaryavir Sehwag India DDCA 19/10/2007 19 BATTER RHB RIGHT ARM Leg Spin Uncapped 30 Sehwag
89 13 UBA2 Abhinav Manohar India KSCA 16/09/1994 32 BATTER RHB RIGHT ARM Leg Spin 27 Uncapped 30 Manohar
90 13 UBA2 Ashwin Hebbar India ACA 15/11/1995 31 BATTER RHB RIGHT ARM Medium Fast 0 Uncapped 30 Hebbar
91 13 UBA2 Atharva Taide India VCA 26/04/2000 26 BATTER LHB LEFT ARM Slow Orthodox 10 Uncapped 30 Taide
92 13 UBA2 Balasubramaniam Sachin India TNCA 30/08/2003 23 BATTER LHB RIGHT ARM Off Spin Uncapped 30 Sachin
93 13 UBA2 Kodimela Himateja India HYCA 06/09/2001 25 BATTER LHB RIGHT ARM Off Spin Uncapped 30 Himateja
94 13 UBA2 Shikhar Mohan India JSCA 18/05/2005 21 BATTER LHB LEFT ARM Slow Orthodox Uncapped 30 Mohan
95 13 UBA2 Vihaan Malhotra India PCA 01/01/2007 20 BATTER LHB RIGHT ARM Off Spin 0 RCB 0 Uncapped 30 Malhotra
96 14 UAL2 Emanjot Singh Chahal India PCA 17/08/2004 22 ALL-ROUNDER RHB LEFT ARM Slow Orthodox 0 RR 0 Uncapped 30 Chahal
97 14 UAL2 Karan Lal India CAB 19/10/2000 26 ALL-ROUNDER RHB RIGHT ARM Off Spin Uncapped 30 Lal
98 14 UAL2 Mangesh Yadav India MPCA 10/10/2002 24 ALL-ROUNDER LHB LEFT ARM Fast 0 RCB 0 Uncapped 30 Yadav
99 14 UAL2 Md Kounain Quraishi India JSCA 29/09/2002 24 ALL-ROUNDER RHB RIGHT ARM Off Spin Uncapped 30 Quraishi
100 14 UAL2 Nachiket Bhute India VCA 01/11/1999 27 ALL-ROUNDER RHB RIGHT ARM Medium Fast Uncapped 30 Bhute
101 14 UAL2 Samant Jakhar India HCA 28/01/2004 23 ALL-ROUNDER RHB RIGHT ARM Medium Fast Uncapped 30 Jakhar
102 14 UAL2 Sanvir Singh India PCA 12/10/1996 30 ALL-ROUNDER RHB RIGHT ARM Fast 6 Uncapped 30 Singh
103 14 UAL2 Yudhvir Singh India JKCA 13/09/1997 29 ALL-ROUNDER RHB RIGHT ARM Fast 9 RR 0 Uncapped 30 Singh
104 15 UWK2 Andries Gous USA 24/11/1993 33 WICKETKEEPER RHB Associate 50 Gous
105 15 UWK2 Aryan Juyal India UPCA 11/11/2001 25 WICKETKEEPER RHB 0 Uncapped 30 Juyal
106 15 UWK2 Harvansh Pangalia India SCA 03/11/2006 20 WICKETKEEPER LHB Uncapped 30 Pangalia
107 15 UWK2 Harvik Desai India SCA 04/10/1999 27 WICKETKEEPER RHB 0 Uncapped 30 Desai
108 15 UWK2 Kunal Chandela India CAU 07/07/1994 32 WICKETKEEPER RHB RIGHT ARM Off Spin Uncapped 30 Chandela
109 15 UWK2 Kunal Singh Rathore India RCA 09/10/2002 24 WICKETKEEPER LHB 1 Uncapped 30 Rathore
110 15 UWK2 Robin Minz India JSCA 13/09/2002 24 WICKETKEEPER LHB 4 MI 2 Uncapped 30 Minz
111 15 UWK2 Ruchit Ahir India SCA 28/10/2000 26 WICKETKEEPER RHB 0 MI 0 Uncapped 30 Ahir
112 16 UFA2 Chetan Sakariya India SCA 28/02/1998 29 BOWLER LHB LEFT ARM Medium Fast 20 Uncapped 30 Sakariya
113 16 UFA2 Harsh Raj India JSCA 09/11/2004 22 BOWLER RHB LEFT ARM Fast Uncapped 30 Raj
114 16 UFA2 Ishant Sharma India DDCA 02/09/1988 38 BOWLER RHB RIGHT ARM Fast 117 GT 0 Uncapped 50 Sharma
115 16 UFA2 M Nidheesh India KCA 05/09/1991 35 BOWLER RHB RIGHT ARM Fast 0 Uncapped 30 Nidheesh
116 16 UFA2 Rishabh Rajput India UPCA 30/12/2004 22 BOWLER LHB LEFT ARM Fast Uncapped 30 Rajput
117 16 UFA2 Safvan Patel India BCA 03/10/1998 28 BOWLER RHB LEFT ARM Medium Fast Uncapped 30 Patel
118 16 UFA2 Simarjeet Singh India DDCA 17/01/1998 29 BOWLER RHB RIGHT ARM Fast 14 Uncapped 30 Singh
119 16 UFA2 Vivek Shelar India MACA 11/03/2000 27 BOWLER RHB RIGHT ARM Fast Uncapped 30 Shelar
120 17 USP2 Amit Kumar India JSCA 02/11/2002 24 BOWLER RHB RIGHT ARM Leg Spin 0 SRH 0 Uncapped 30 Kumar
121 17 USP2 Jhathavedh Subramanyan India TNCA 16/09/1999 27 BOWLER RHB RIGHT ARM Leg Spin 0 Uncapped 30 Subramanyan
122 17 USP2 Karthik B Nair India KCA 04/08/1996 30 BOWLER RHB RIGHT ARM Leg Spin Uncapped 30 Nair
123 17 USP2 Mohit Rathee India HCA 13/01/1999 28 BOWLER RHB RIGHT ARM Leg Spin 1 Uncapped 30 Rathee
124 17 USP2 Rahul Bhutra India TNCA 30/03/2002 25 BOWLER LHB RIGHT ARM Leg Spin Uncapped 30 Bhutra
125 17 USP2 Rohan Bhutra India TNCA 30/03/2002 25 BOWLER RHB RIGHT ARM Leg Spin Uncapped 30 Bhutra
126 17 USP2 Vignesh Puthur India KCA 02/03/2001 26 BOWLER RHB LEFT ARM Unorthodox 5 RR 0 Uncapped 30 Puthur
127 17 USP2 Vishal Nishad India UPCA 01/04/2005 22 BOWLER RHB RIGHT ARM Leg Spin 0 PBKS 0 Uncapped 30 Nishad
128 18 AL3 Daniel Sams Australia 27/10/1992 34 ALL-ROUNDER RHB LEFT ARM Fast 10 17 Capped 150 Sams
129 18 AL3 David Wiese South Africa 18/05/1985 41 ALL-ROUNDER RHB RIGHT ARM Medium Fast 15 54 19 Capped 150 Wiese
130 18 AL3 Matthew Forde West Indies 29/04/2002 24 ALL-ROUNDER RHB RIGHT ARM Fast 22 29 Capped 125 Forde
131 18 AL3 Mohammad Nabi Afghanistan 01/01/1985 42 ALL-ROUNDER RHB RIGHT ARM Off Spin 3 181 155 24 Capped 100 Nabi
132 18 AL3 Nqobani Mokoena South Africa 05/05/2006 20 ALL-ROUNDER RHB RIGHT ARM Fast 3 6 Capped 75 Mokoena
133 18 AL3 Roston Chase West Indies 22/03/1992 35 ALL-ROUNDER RHB RIGHT ARM Off Spin 63 73 65 Capped 75 Chase
134 19 FA3 Adam Milne New Zealand 13/04/1992 34 BOWLER RHB RIGHT ARM Fast 50 60 11 RR 1 Capped 200 Milne
135 19 FA3 Blessing Muzarabani Zimbabwe 02/10/1996 30 BOWLER RHB RIGHT ARM Fast 21 65 100 2 KKR 2 Capped 75 Muzarabani
136 19 FA3 Dilshan Madushanka Sri Lanka 18/09/2000 26 BOWLER RHB LEFT ARM Fast 2 36 22 1 SRH 1 Capped 75 Madushanka
137 19 FA3 Fazalhaq Farooqi Afghanistan 22/09/2000 26 BOWLER RHB LEFT ARM Fast Medium 46 59 12 Capped 200 Farooqi
138 19 FA3 Gerald Coetzee South Africa 02/10/2000 26 BOWLER RHB RIGHT ARM Fast 5 16 18 14 SRH 0 Capped 200 Coetzee
139 19 FA3 Ottneil Baartman South Africa 18/03/1993 34 BOWLER RHB RIGHT ARM Fast Medium 6 21 Capped 100 Baartman
140 19 FA3 Umesh Yadav India PCA 25/10/1987 39 BOWLER RHB RIGHT ARM Fast Medium 57 75 9 148 Capped 100 Yadav
141 19 FA3 Will O'Rourke New Zealand 06/08/2001 25 BOWLER RHB RIGHT ARM Fast 14 20 7 3 Capped 200 O'Rourke
142 20 UBA3 Ajay Mandal India CSCSCA 25/02/1996 31 BATTER LHB LEFT ARM Unorthodox 0 DC 0 Uncapped 30 Mandal
143 20 UBA3 Aman Mokhade India VCA 16/01/2001 26 BATTER RHB RIGHT ARM Off Spin Uncapped 30 Mokhade
144 20 UBA3 Ankit Kumar India HCA 01/11/1997 29 BATTER RHB RIGHT ARM Medium Fast Uncapped 30 Kumar
145 20 UBA3 Anmolpreet Singh India PCA 28/03/1998 29 BATTER RHB RIGHT ARM Off Spin 9 Uncapped 30 Singh
146 20 UBA3 Jay Jain India MCA 31/01/2003 24 BATTER LHB RIGHT ARM Leg Spin Uncapped 30 Jain
147 20 UBA3 Manan Vohra India UTCA 18/07/1993 33 BATTER RHB 56 Uncapped 30 Vohra
148 20 UBA3 Paul Walter England 28/05/1994 32 BATTER LHB LEFT ARM Medium Fast Uncapped 50 Walter
149 20 UBA3 Rahul Kumar India PCA 01/05/2007 19 BATTER LHB RIGHT ARM Off Spin Uncapped 30 Kumar
150 21 UAL3 Arjun Rajput India PCA 25/09/2007 19 ALL-ROUNDER LHB RIGHT ARM Off Spin Uncapped 30 Rajput
151 21 UAL3 Ayush Vartak India MCA 29/10/2004 22 ALL-ROUNDER RHB RIGHT ARM Medium Fast Uncapped 30 Vartak
152 21 UAL3 Deepesh Devendran India TNCA 04/01/2008 19 ALL-ROUNDER RHB RIGHT ARM Fast Uncapped 30 Devendran
153 21 UAL3 Kartik Yadav India UPCA 11/11/2006 20 ALL-ROUNDER LHB LEFT ARM Slow Orthodox Uncapped 30 Yadav
154 21 UAL3 Mohit Ulva India SCA 30/12/2007 19 ALL-ROUNDER RHB RIGHT ARM Medium Fast Uncapped 30 Ulva
155 21 UAL3 R S Ambrish India TNCA 28/05/2007 19 ALL-ROUNDER LHB RIGHT ARM Medium Fast Uncapped 30 Ambrish
156 21 UAL3 Tripuresh Singh India MPCA 13/04/2002 24 ALL-ROUNDER RHB RIGHT ARM Medium Fast Uncapped 30 Singh
157 21 UAL3 Varun Bisht India VCA 05/01/2004 23 ALL-ROUNDER RHB RIGHT ARM Off Spin Uncapped 30 Bisht
158 22 UWK3 Abhishek Pathak India MPCA 17/02/1997 30 WICKETKEEPER RHB RIGHT ARM Off Spin Uncapped 30 Pathak
159 22 UWK3 Aditya Raval India GCA 16/02/2005 22 WICKETKEEPER RHB Uncapped 30 Raval
160 22 UWK3 Ashish Siwach India HCA 22/12/2006 20 WICKETKEEPER RHB Uncapped 30 Siwach
161 22 UWK3 Athish SR India TNCA 17/07/2004 22 WICKETKEEPER LHB Uncapped 30 SR
162 22 UWK3 Dinesh Bana India HCA 15/09/2004 22 WICKETKEEPER RHB Uncapped 30 Bana
163 22 UWK3 Hardik Tamore India MCA 20/10/1997 29 WICKETKEEPER RHB Uncapped 30 Tamore
164 22 UWK3 Rituraj Sharma India UPCA 27/11/2002 24 WICKETKEEPER LHB Uncapped 30 Sharma
165 22 UWK3 Tushar Raheja India TNCA 07/02/2001 26 WICKETKEEPER LHB Uncapped 30 Raheja
166 23 UFA3 Jakeem Pollard West Indies 26/02/2008 19 BOWLER LHB LEFT ARM Fast Uncapped 40 Pollard
167 23 UFA3 KM Asif India KCA 24/07/1993 33 BOWLER RHB RIGHT ARM Fast Medium 7 Uncapped 30 Asif
168 23 UFA3 Kuldip Yadav India CAM 15/10/1996 30 BOWLER LHB LEFT ARM Medium Fast 3 CSK 0 Uncapped 30 Yadav
169 23 UFA3 Navpreet Singh India PCA 18/03/2002 25 BOWLER RHB RIGHT ARM Fast Uncapped 30 Singh
170 23 UFA3 Pranav Ragavendra India TNCA 25/02/2008 19 BOWLER RHB RIGHT ARM Fast Uncapped 30 Ragavendra
171 23 UFA3 Sahil Bhaskar India PCA 30/08/2004 22 BOWLER RHB RIGHT ARM Fast Uncapped 30 Bhaskar
172 23 UFA3 Sayan Ghosh India CAB 16/09/1992 34 BOWLER RHB RIGHT ARM Fast Medium 0 Uncapped 30 Ghosh
173 23 UFA3 Tom Balkin Australia 08/01/2004 23 BOWLER RHB RIGHT ARM Fast Uncapped 30 Balkin
174 24 USP3 Aniket Rahal India CAU 30/12/2003 23 BOWLER RHB LEFT ARM Unorthodox Uncapped 30 Rahal
175 24 USP3 Jassinder Singh India PCA 14/12/1996 30 BOWLER RHB RIGHT ARM Off Spin Uncapped 30 Singh
176 24 USP3 Jikku Bright India KCA 16/01/1997 30 BOWLER RHB RIGHT ARM Off Spin Uncapped 30 Bright
177 24 USP3 Jishan Adil India CAP 02/09/2000 26 BOWLER RHB RIGHT ARM Leg Spin Uncapped 30 Adil
178 24 USP3 Khairullah Nikmal Afghanistan 20/03/2008 19 BOWLER RHB RIGHT ARM Leg Spin Uncapped 30 Nikmal
179 24 USP3 Mayur Patel India MPCA 01/01/2002 25 BOWLER RHB RIGHT ARM Leg Spin Uncapped 30 Patel
180 24 USP3 Ramesh Kumar India PCA 01/01/1999 28 BOWLER LHB LEFT ARM Slow Orthodox 0 Uncapped 30 Kumar
181 24 USP3 Tejpreet Singh India PCA 11/08/2000 26 BOWLER RHB RIGHT ARM Leg Spin Uncapped 30 Singh
182 25 AL4 Chris Green Australia 01/10/1993 33 ALL-ROUNDER RHB RIGHT ARM Off Spin 1 1 Capped 75 Green
183 25 AL4 Dunith Wellalage Sri Lanka 09/01/2003 24 ALL-ROUNDER LHB LEFT ARM Slow Orthodox 1 41 19 Capped 100 Wellalage
184 25 AL4 Eathan Bosch South Africa 27/04/1998 28 ALL-ROUNDER RHB RIGHT ARM Fast Medium 3 4 Capped 75 Bosch
185 25 AL4 Jason Smith South Africa 11/10/1994 32 ALL-ROUNDER RHB RIGHT ARM Medium Fast 6 11 Capped 75 Smith
186 25 AL4 Zak Foulkes New Zealand 05/06/2002 24 ALL-ROUNDER RHB RIGHT ARM Fast Medium 6 9 22 0 CSK 0 Capped 100 Foulkes
187 26 FA4 Billy Stanlake Australia 04/11/1994 32 BOWLER LHB RIGHT ARM Fast 9 20 6 Capped 125 Stanlake
188 26 FA4 Dushmantha Chameera Sri Lanka 11/01/1992 35 BOWLER RHB RIGHT ARM Fast 12 61 83 20 DC 1 Capped 100 Chameera
189 26 FA4 Kwena Maphaka South Africa 08/04/2006 20 BOWLER LHB LEFT ARM Fast 2 5 22 4 RR 0 Capped 75 Maphaka
190 26 FA4 Lizaad Williams South Africa 01/10/1993 33 BOWLER LHB RIGHT ARM Fast 2 10 20 2 Capped 75 Williams
191 26 FA4 Matthew Fisher New Zealand 10/11/1999 27 BOWLER RHB RIGHT ARM Fast Medium 1 7 3 Capped 100 Fisher
192 27 UBA4 Aarya Desai India GUCA 03/04/2003 23 BATTER LHB RIGHT ARM Off Spin 0 Uncapped 30 Desai
193 27 UBA4 Adarsh Singh India UPCA 03/12/2005 21 BATTER RHB Uncapped 30 Singh
194 27 UBA4 Danish Malewar India VCA 08/10/2003 23 BATTER RHB RIGHT ARM Leg Spin 2 MI 2 Uncapped 30 Malewar
195 27 UBA4 Parth Choudhary India MPCA 15/03/2005 22 BATTER RHB Uncapped 30 Choudhary
196 27 UBA4 Rohan Kunnummal India KCA 10/05/1998 28 BATTER RHB RIGHT ARM Leg Spin Uncapped 30 Kunnummal
197 27 UBA4 Sachin Yadav India RCA 14/10/2004 22 BATTER LHB RIGHT ARM Off Spin Uncapped 30 Yadav
198 27 UBA4 Salman Nizar India KCA 30/06/1997 29 BATTER LHB Uncapped 30 Nizar
199 27 UBA4 Yajas Sharma India DDCA 21/08/2005 21 BATTER RHB RIGHT ARM Off Spin Uncapped 30 Sharma
200 28 UAL4 Aman Bhadoriya India MPCA 15/10/2001 25 ALL-ROUNDER RHB LEFT ARM Slow Orthodox Uncapped 30 Bhadoriya
201 28 UAL4 Arjun Azad India UTCA 08/08/2001 25 ALL-ROUNDER RHB RIGHT ARM Leg Spin Uncapped 30 Azad
202 28 UAL4 Aryaman Singh India HPCA 30/04/2002 24 ALL-ROUNDER RHB LEFT ARM Slow Orthodox Uncapped 30 Singh
203 28 UAL4 Maxwell Swaminathan India MCA 18/01/1999 28 ALL-ROUNDER RHB RIGHT ARM Off Spin Uncapped 30 Swaminathan
204 28 UAL4 Pugazhendi Akash India CAP 28/11/2003 23 ALL-ROUNDER LHB RIGHT ARM Off Spin Uncapped 30 Akash
205 28 UAL4 Ritik Tada India MPCA 10/10/2002 24 ALL-ROUNDER RHB RIGHT ARM Medium Fast Uncapped 30 Tada
206 28 UAL4 Sunny Sandhu India TNCA 15/10/2003 23 ALL-ROUNDER RHB RIGHT ARM Medium Fast Uncapped 30 Sandhu
207 28 UAL4 Yash Kadam India VCA 29/12/1999 27 ALL-ROUNDER LHB RIGHT ARM Off Spin Uncapped 30 Kadam
208 29 UFA4 Anshuman Hooda India DDCA 04/01/2001 26 BOWLER RHB RIGHT ARM Fast Uncapped 30 Hooda
209 29 UFA4 Arbind Rai India KSCA 26/10/2001 25 BOWLER RHB RIGHT ARM Medium Fast Uncapped 30 Rai
210 29 UFA4 Atif Mushtaq India JKCA 20/03/2003 24 BOWLER LHB RIGHT ARM Fast Uncapped 30 Mushtaq
211 29 UFA4 Ishant Bhardwaj India HCA 13/10/2003 23 BOWLER RHB LEFT ARM Fast Uncapped 30 Bhardwaj
212 29 UFA4 JJ Basson South Africa 07/04/2008 18 BOWLER LHB LEFT ARM Fast Uncapped 30 Basson
213 29 UFA4 Rakshan Readdi India HYCA 29/09/2000 26 BOWLER RHB RIGHT ARM Fast Uncapped 30 Readdi
214 29 UFA4 Vidwath Kaverappa India KSCA 25/02/1999 28 BOWLER RHB RIGHT ARM Fast Medium 1 Uncapped 30 Kaverappa
215 29 UFA4 Vijay Kumar India UPCA 24/12/2005 21 BOWLER RHB RIGHT ARM Fast Uncapped 30 Kumar
216 30 FA5 Blair Tickner New Zealand 13/10/1993 33 BOWLER RHB RIGHT ARM Fast Medium 6 21 19 Capped 100 Tickner
217 30 FA5 Jayden Seales West Indies 10/09/2001 25 BOWLER LHB RIGHT ARM Fast Medium 32 36 9 Capped 150 Seales
218 30 FA5 Matthew Potts England 29/10/1998 28 BOWLER RHB RIGHT ARM Fast Medium 11 11 1 Capped 75 Potts
219 30 FA5 Reece Topley England 21/02/1994 33 BOWLER RHB LEFT ARM Fast 30 35 6 Capped 75 Topley
220 30 FA5 Richard Gleeson England 02/12/1987 39 BOWLER RHB RIGHT ARM Fast 6 3 RCB 0 Capped 150 Gleeson
221 31 UBA5 Anirudh Singh India RCA 15/10/2002 24 BATTER RHB RIGHT ARM Off Spin Uncapped 30 Singh
222 31 UBA5 Anmol Sharma India DDCA 10/12/2000 26 BATTER RHB RIGHT ARM Off Spin Uncapped 30 Sharma
223 31 UBA5 Matthew de Villiers South Africa 21/11/2000 26 BATTER RHB Uncapped 30 de Villiers
224 31 UBA5 Musaif Ajaz India JKCA 03/08/2002 24 BATTER RHB RIGHT ARM Off Spin Uncapped 30 Ajaz
225 31 UBA5 Rahul Raj Namala India CAU 10/05/2000 26 BATTER RHB RIGHT ARM Off Spin Uncapped 30 Namala
226 32 UAL5 Atharva Ankolekar India MCA 26/09/2000 26 ALL-ROUNDER LHB LEFT ARM Slow Orthodox 0 MI 0 Uncapped 30 Ankolekar
227 32 UAL5 Daksh Kamra India HCA 09/01/2003 24 ALL-ROUNDER RHB RIGHT ARM Leg Spin 0 KKR 0 Uncapped 30 Kamra
228 32 UAL5 Dev Lakra India DDCA 27/01/2003 24 ALL-ROUNDER RHB RIGHT ARM Medium Fast Uncapped 30 Lakra
229 32 UAL5 Eden Apple Tom India KCA 02/07/2005 21 ALL-ROUNDER RHB RIGHT ARM Fast Uncapped 30 Tom
230 32 UAL5 Jordan Thompson England 09/10/1996 30 ALL-ROUNDER LHB RIGHT ARM Fast Medium Uncapped 50 Thompson
231 32 UAL5 Madhav Singh Pathania India PCA 02/10/2000 26 ALL-ROUNDER LHB LEFT ARM Slow Orthodox Uncapped 30 Pathania
232 32 UAL5 Sairaj Patil India MCA 31/10/1996 30 ALL-ROUNDER RHB RIGHT ARM Medium Fast Uncapped 30 Patil
233 32 UAL5 Swapnil Singh India TNCA 22/01/1991 36 ALL-ROUNDER RHB LEFT ARM Slow Orthodox 14 RCB 0 Uncapped 30 Singh
234 33 UFA5 Divansh Rawat India DDCA 18/09/2005 21 BOWLER RHB RIGHT ARM Fast Uncapped 50 Rawat
235 33 UFA5 Ganesh Suthar India HCA 24/10/2003 23 BOWLER RHB RIGHT ARM Fast Medium Uncapped 30 Suthar
236 33 UFA5 Jitender Rana India HPCA 29/05/1998 28 BOWLER RHB RIGHT ARM Fast Uncapped 30 Rana
237 33 UFA5 Lalit Yadav India OCA 17/12/1995 31 BOWLER RHB RIGHT ARM Fast Uncapped 30 Yadav
238 33 UFA5 Manit Jasrotia India JKCA 19/11/2003 23 BOWLER RHB RIGHT ARM Fast Medium Uncapped 30 Jasrotia
239 33 UFA5 Parush Mandal India MPCA 24/08/2003 23 BOWLER RHB RIGHT ARM Fast Uncapped 30 Mandal
240 34 UBA6 Dheeraj Kumar India ACA 04/09/1999 27 BATTER RHB RIGHT ARM Off Spin Uncapped 30 Kumar
241 34 UBA6 S Sooraj Varma India ACA 24/11/2002 24 BATTER RHB Uncapped 30 Varma
242 34 UBA6 Shubham Khajuria India JKCA 13/09/1995 31 BATTER RHB RIGHT ARM Off Spin Uncapped 30 Khajuria
243 34 UBA6 Sumeir Zaveri India MCA 09/11/2002 24 BATTER RHB RIGHT ARM Medium Fast Uncapped 30 Zaveri
244 34 UBA6 Yash Bhatia India DDCA 09/01/2005 22 BATTER RHB RIGHT ARM Off Spin Uncapped 30 Bhatia
245 35 UAL6 Aman Khan India CAP 23/11/1996 30 ALL-ROUNDER RHB RIGHT ARM Medium Fast 12 CSK 0 Uncapped 30 Khan
246 35 UAL6 Atit Sheth India BCA 03/02/1996 31 ALL-ROUNDER RHB RIGHT ARM Medium Fast Uncapped 30 Sheth
247 35 UAL6 Chiragvir Dhindsa India UTCA 30/01/2001 26 ALL-ROUNDER RHB RIGHT ARM Off Spin Uncapped 30 Dhindsa
248 35 UAL6 Hrithik Shokeen India DDCA 14/08/2000 26 ALL-ROUNDER RHB RIGHT ARM Off Spin 13 Uncapped 30 Shokeen
249 35 UAL6 Mayank Rawat India DDCA 04/12/1999 27 ALL-ROUNDER RHB RIGHT ARM Off Spin 1 MI 1 Uncapped 30 Rawat
250 35 UAL6 Praveen Dubey India KSCA 01/07/1993 33 ALL-ROUNDER RHB RIGHT ARM Leg Spin 5 PBKS 0 Uncapped 30 Dubey
251 35 UAL6 Tanush Kotian India MCA 16/10/1998 28 ALL-ROUNDER RHB RIGHT ARM Off Spin 1 Uncapped 30 Kotian
252 35 UAL6 Yuvraj Chaudhary India CAU 06/10/2001 25 ALL-ROUNDER LHB LEFT ARM Slow Orthodox 0 Uncapped 30 Chaudhary
253 36 UFA6 Ajay Yadav India DDCA 09/09/2000 26 BOWLER LHB RIGHT ARM Fast Uncapped 30 Yadav
254 36 UFA6 Gideon Peters South Africa 06/08/1999 27 BOWLER RHB RIGHT ARM Fast Uncapped 30 Peters
255 36 UFA6 Harsh Tanna India MCA 09/11/1998 28 BOWLER LHB LEFT ARM Fast Uncapped 30 Tanna
256 36 UFA6 Irfan Umair India MCA 27/07/1996 30 BOWLER LHB LEFT ARM Medium Fast Uncapped 30 Umair
257 36 UFA6 Sayed Irfan Aftab India CAB 20/11/2003 23 BOWLER RHB RIGHT ARM Fast Uncapped 30 Aftab
258 36 UFA6 Sunil Kumar India JKCA 11/03/1997 30 BOWLER RHB LEFT ARM Medium Fast Uncapped 30 Kumar
259 37 UAL7 Divyansh Joshi India UPCA 24/09/2001 25 ALL-ROUNDER RHB RIGHT ARM Fast Medium Uncapped 30 Joshi
260 37 UAL7 Kartik Siddhu India UPCA 24/09/2005 21 ALL-ROUNDER RHB RIGHT ARM Leg Spin Uncapped 30 Siddhu
261 37 UAL7 R Rajkumar India TNCA 21/09/1993 33 ALL-ROUNDER RHB RIGHT ARM Medium Fast Uncapped 30 Rajkumar
262 37 UAL7 Rajandeep Singh India JSCA 05/09/2002 24 ALL-ROUNDER RHB RIGHT ARM Medium Fast Uncapped 30 Singh
263 37 UAL7 Sammar Gajjar India SCA 14/08/2003 23 ALL-ROUNDER LHB LEFT ARM Slow Orthodox Uncapped 30 Gajjar
264 37 UAL7 Shubhang Hegde India KSCA 30/03/2001 26 ALL-ROUNDER LHB LEFT ARM Slow Orthodox Uncapped 30 Hegde
265 37 UAL7 Vanshaj Sharma India JKCA 11/08/2003 23 ALL-ROUNDER LHB LEFT ARM Slow Orthodox Uncapped 30 Sharma
266 37 UAL7 Yash Dabas India DDCA 08/12/2004 22 ALL-ROUNDER RHB RIGHT ARM Medium Fast Uncapped 30 Dabas
267 38 UAL8 Amshi de Silva USA 11/11/2001 25 ALL-ROUNDER RHB RIGHT ARM Fast Associate 40 de Silva
268 38 UAL8 Aryan Pandey India MPCA 23/01/2004 23 ALL-ROUNDER RHB RIGHT ARM Medium Fast Uncapped 30 Pandey
269 38 UAL8 Ashwanth Valthapa India TNCA 16/06/2001 25 ALL-ROUNDER LHB RIGHT ARM Off Spin Uncapped 30 Valthapa
270 38 UAL8 Harsh Tyagi India DDCA 23/12/1999 27 ALL-ROUNDER LHB LEFT ARM Slow Orthodox Uncapped 30 Tyagi
271 38 UAL8 Luckyraj Vaghela India SCA 14/04/2002 24 ALL-ROUNDER RHB RIGHT ARM Medium Fast Uncapped 30 Vaghela
272 38 UAL8 Mopada Ravikiran India ACA 20/07/2002 24 ALL-ROUNDER RHB RIGHT ARM Leg Spin Uncapped 30 Ravikiran
273 38 UAL8 Rohit Kumar India CAB 19/11/2001 25 ALL-ROUNDER RHB RIGHT ARM Fast Uncapped 30 Kumar
274 38 UAL8 Yash Rathod India VCA 16/05/2000 26 ALL-ROUNDER LHB RIGHT ARM Leg Spin Uncapped 30 Rathod
275 39 UAL9 Ankit Dabas India DDCA 14/11/1992 34 ALL-ROUNDER RHB RIGHT ARM Off Spin Uncapped 30 Dabas
276 39 UAL9 Irfan ul-Haq India CAP 08/04/1996 30 ALL-ROUNDER RHB RIGHT ARM Medium Fast Uncapped 30 ul-Haq
277 39 UAL9 Jitender Pal India CAU 20/12/1999 27 ALL-ROUNDER RHB RIGHT ARM Off Spin Uncapped 30 Pal
278 39 UAL9 Jonty Sidhu India DDCA 09/12/1997 29 ALL-ROUNDER LHB RIGHT ARM Off Spin Uncapped 30 Sidhu
279 39 UAL9 Pavan Shankar India CAP 27/12/1998 28 ALL-ROUNDER RHB RIGHT ARM Leg Spin Uncapped 30 Shankar
280 39 UAL9 Rohan Rana India DDCA 12/01/2002 25 ALL-ROUNDER RHB RIGHT ARM Medium Fast Uncapped 30 Rana
281 39 UAL9 Siddhant Bansal India DDCA 15/03/1999 28 ALL-ROUNDER RHB LEFT ARM Unorthodox Uncapped 30 Bansal
282 39 UAL9 Sumit Sharma India PCA 09/07/2000 26 ALL-ROUNDER RHB RIGHT ARM Fast Uncapped 30 Sharma
""".strip()

COUNTRIES = [
    "New Zealand",
    "South Africa",
    "West Indies",
    "Sri Lanka",
    "Afghanistan",
    "Australia",
    "Zimbabwe",
    "England",
    "India",
    "USA",
]

IPL_TEAMS = {"CSK", "MI", "RCB", "KKR", "SRH", "RR", "DC", "PBKS", "GT", "LSG"}

SET_CATEGORY_PREFIX = {
    "BA": "BATTERS_CAPPED",
    "AL": "ALL_ROUNDERS_CAPPED",
    "WK": "WICKETKEEPERS_CAPPED",
    "FA": "FAST_BOWLERS_CAPPED",
    "SP": "SPINNERS_CAPPED",
    "UBA": "BATTERS_UNCAPPED",
    "UAL": "ALL_ROUNDERS_UNCAPPED",
    "UWK": "WICKETKEEPERS_UNCAPPED",
    "UFA": "FAST_BOWLERS_UNCAPPED",
    "USP": "SPINNERS_UNCAPPED",
}

# Domain-calibrated tactical archetype overrides for marquee & known IPL regulars
KNOWN_ARCHETYPES: dict[str, dict[str, float]] = {
    "Jake Fraser-McGurk": {"PP_OPENER": 0.92, "SPIN_BASHER_MID": 0.45},
    "Pathum Nissanka": {"PP_OPENER": 0.85, "ANCHOR_TOP": 0.72},
    "Shimron Hetmyer": {"FINISHER": 0.92, "SPIN_BASHER_MID": 0.65},
    "Daryl Mitchell": {"SPIN_BASHER_MID": 0.86, "ANCHOR_TOP": 0.68, "FINISHER": 0.50},
    "Karun Nair": {"ANCHOR_TOP": 0.76, "SPIN_BASHER_MID": 0.58},
    "Bevon Jacobs": {"FINISHER": 0.80, "SPIN_BASHER_MID": 0.55},
    "Ben Stokes": {"PACE_AR": 0.90, "FINISHER": 0.72, "ANCHOR_TOP": 0.60},
    "Rachin Ravindra": {"PP_OPENER": 0.84, "SPIN_AR": 0.72, "ANCHOR_TOP": 0.68},
    "Wanindu Hasaranga": {"QUALITY_SPINNER": 0.94, "SPIN_AR": 0.82},
    "Deepak Hooda": {"SPIN_BASHER_MID": 0.72, "SPIN_AR": 0.55},
    "Shai Hope": {"WK_BATTER": 0.84, "ANCHOR_TOP": 0.78},
    "Kusal Mendis": {"WK_BATTER": 0.82, "PP_OPENER": 0.75},
    "Rahul Tripathi": {"WK_BATTER": 0.62, "PP_OPENER": 0.76, "SPIN_BASHER_MID": 0.74},
    "Anrich Nortje": {"DEATH_PACER": 0.88, "PP_PACER": 0.84},
    "Avesh Khan": {"DEATH_PACER": 0.84, "PP_PACER": 0.72},
    "Deepak Chahar": {"PP_PACER": 0.92, "DEATH_PACER": 0.45},
    "Matheesha Pathirana": {"DEATH_PACER": 0.96, "PP_PACER": 0.42},
    "Trent Boult": {"PP_PACER": 0.96, "DEATH_PACER": 0.65},
    "Tushar Deshpande": {"PP_PACER": 0.74, "DEATH_PACER": 0.72},
    "Akash Deep": {"PP_PACER": 0.78, "DEATH_PACER": 0.62},
    "Jaydev Unadkat": {"PP_PACER": 0.70, "DEATH_PACER": 0.64},
    "Allah Mohammad Ghazanfar": {"QUALITY_SPINNER": 0.90, "SPIN_AR": 0.42},
    "Maheesh Theekshana": {"QUALITY_SPINNER": 0.86},
    "Mujeeb Ur Rahman": {"QUALITY_SPINNER": 0.84},
    "Nitish Rana": {"SPIN_BASHER_MID": 0.84, "ANCHOR_TOP": 0.68, "SPIN_AR": 0.40},
    "Shahrukh Khan": {"FINISHER": 0.82, "SPIN_BASHER_MID": 0.55},
    "Mahipal Lomror": {"SPIN_BASHER_MID": 0.72, "FINISHER": 0.62},
    "Nehal Wadhera": {"SPIN_BASHER_MID": 0.80, "FINISHER": 0.74},
    "Abishek Porel": {"WK_BATTER": 0.82, "PP_OPENER": 0.78},
    "Mayank Markande": {"QUALITY_SPINNER": 0.76},
    "Spencer Johnson": {"PP_PACER": 0.82, "DEATH_PACER": 0.76},
    "Gerald Coetzee": {"PP_PACER": 0.78, "DEATH_PACER": 0.80},
    "Fazalhaq Farooqi": {"PP_PACER": 0.84, "DEATH_PACER": 0.76},
    "Will O'Rourke": {"PP_PACER": 0.82, "DEATH_PACER": 0.74},
    "Adam Milne": {"PP_PACER": 0.78, "DEATH_PACER": 0.74},
    "Umran Malik": {"PP_PACER": 0.68, "DEATH_PACER": 0.66},
    "Michael Bracewell": {"SPIN_AR": 0.80, "FINISHER": 0.70},
    "Tom Curran": {"PACE_AR": 0.76, "DEATH_PACER": 0.70},
    "Wiaan Mulder": {"PACE_AR": 0.78, "PP_PACER": 0.62},
    "Mohammad Nabi": {"SPIN_AR": 0.78, "QUALITY_SPINNER": 0.68},
    "Dunith Wellalage": {"SPIN_AR": 0.76, "QUALITY_SPINNER": 0.72},
    "Kwena Maphaka": {"PP_PACER": 0.74, "DEATH_PACER": 0.76},
    "Reece Topley": {"PP_PACER": 0.82, "DEATH_PACER": 0.66},
    "Dushmantha Chameera": {"PP_PACER": 0.76, "DEATH_PACER": 0.72},
    "Abhinav Manohar": {"FINISHER": 0.76, "SPIN_BASHER_MID": 0.62},
}

LINE_RE = re.compile(
    r"^(?P<lot>\d+)\s+(?P<set_no>\d+)\s+(?P<set_code>[A-Z]+\d+)\s+(?P<rest>.+?)\s+"
    r"(?P<dob>\d{2}/\d{2}/\d{4})\s+(?P<age>\d+)\s+"
    r"(?P<spec>ALL-ROUNDER|WICKETKEEPER|BATTER|BOWLER)\s+"
    r"(?P<hand>RHB|LHB)(?:\s+(?P<tail>.+?))?\s+"
    r"(?P<cua>Capped|Uncapped|Associate)\s+(?P<price>\d+)\s+(?P<surname_check>.+)$"
)

BOWL_STYLE_RE = re.compile(
    r"^(?P<style>(?:RIGHT|LEFT)\s+ARM\s+(?:Fast Medium|Medium Fast|Slow Orthodox|Off Spin|Leg Spin|Unorthodox|Fast))\s*(?P<caps>.*)$"
)


def parse_line(line: str) -> dict:
    m = LINE_RE.match(line.strip())
    if not m:
        raise ValueError(f"Failed to parse line: {line}")

    lot = int(m.group("lot"))
    set_no = int(m.group("set_no"))
    set_code = m.group("set_code")
    rest = m.group("rest")
    dob = m.group("dob")
    age = int(m.group("age"))
    spec = m.group("spec")
    hand = m.group("hand")
    tail = (m.group("tail") or "").strip()
    cua = m.group("cua")
    price = int(m.group("price"))

    # Extract country and optional state association from `rest`
    country = None
    full_name = None
    state_assoc = ""
    for c in COUNTRIES:
        idx = rest.rfind(f" {c}")
        if idx != -1:
            after = rest[idx + len(c) + 1 :].strip()
            # Ensure exact country match (either end of `rest` or followed by state code for India)
            if after == "" or (c == "India" and re.fullmatch(r"[A-Z]+", after)):
                country = c
                full_name = rest[:idx].strip()
                state_assoc = after
                break
    if not country or not full_name:
        raise ValueError(f"Could not extract country/name from '{rest}' (lot {lot})")

    # Extract bowling style & caps/2026 team from `tail`
    bowling_style = ""
    caps_str = tail
    bm = BOWL_STYLE_RE.match(tail)
    if bm:
        bowling_style = bm.group("style")
        caps_str = bm.group("caps").strip()

    prev_team = ""
    ipl_2026_matches = 0
    ipl_total = 0
    intl_caps_sum = 0

    tokens = caps_str.split() if caps_str else []
    team_idx = next((i for i, t in enumerate(tokens) if t in IPL_TEAMS), None)
    if team_idx is not None:
        prev_team = tokens[team_idx]
        if team_idx + 1 < len(tokens) and tokens[team_idx + 1].isdigit():
            ipl_2026_matches = int(tokens[team_idx + 1])
        pre_nums = [int(t) for t in tokens[:team_idx] if t.isdigit()]
        if pre_nums:
            ipl_total = pre_nums[-1]
            intl_caps_sum = sum(pre_nums[:-1])
    else:
        nums = [int(t) for t in tokens if t.isdigit()]
        if cua == "Uncapped":
            ipl_total = nums[-1] if nums else 0
        else:
            # Capped without 2026 team: last number may be IPL or international caps
            if len(nums) >= 4:
                ipl_total = nums[-1]
                intl_caps_sum = sum(nums[:-1])
            elif nums:
                # Could be intl caps or IPL caps; count total experience cleanly
                intl_caps_sum = sum(nums)
                ipl_total = nums[-1] if len(nums) >= 2 and nums[-1] <= 160 else 0

    return {
        "lot_number": lot,
        "set_number": set_no,
        "set_code": set_code,
        "full_name": full_name,
        "nationality": country,
        "state_association": state_assoc,
        "dob": dob,
        "age": age,
        "specialism": spec,
        "batting_hand": hand,
        "bowling_style": bowling_style,
        "cua": cua,
        "is_overseas": country != "India",
        "is_capped": cua == "Capped",
        "base_price_lakhs": price,
        "prev_team_2026": prev_team,
        "ipl_2026_matches": ipl_2026_matches,
        "ipl_total_matches": ipl_total,
        "intl_caps_sum": intl_caps_sum,
    }


def derive_analytics_profile(p: dict) -> dict:
    """Derive realistic tactical archetypes, VORP, phase impact, and baseline intrinsic value."""
    name = p["full_name"]
    spec = p["specialism"]
    bstyle = p["bowling_style"].lower()
    price = p["base_price_lakhs"]
    set_no = p["set_number"]
    age = p["age"]
    ipl_m = p["ipl_total_matches"]
    ipl_26 = p["ipl_2026_matches"]
    intl_c = p["intl_caps_sum"]
    is_os = p["is_overseas"]
    is_capped = p["is_capped"]

    # Primary role matches engine enum
    primary_role = spec.replace("-", "_")

    # Base quality score (VORP 3.2 .. 9.3) grounded in real caps, recent IPL 2026 matches & reserve price
    price_signal = {200: 7.35, 150: 6.75, 125: 6.35, 100: 6.05, 75: 5.70, 50: 5.55, 40: 5.35, 30: 4.15}.get(price, 4.5)
    exp_boost = min(1.35, (ipl_m / 95.0) * 0.85 + (intl_c / 140.0) * 0.55)
    recent_boost = min(0.85, (ipl_26 / 8.0) * 0.70)
    set_boost = 0.55 if set_no <= 5 else (0.30 if set_no <= 12 else (0.15 if set_no <= 19 else 0.0))
    # Youth upside vs veteran curve
    age_adj = 0.22 if 20 <= age <= 26 else (-0.28 if age >= 36 else 0.0)
    vorp = round(min(9.45, max(3.15, price_signal + exp_boost + recent_boost + set_boost + age_adj)), 2)

    # Tactical archetypes
    if name in KNOWN_ARCHETYPES:
        archetypes = dict(KNOWN_ARCHETYPES[name])
    else:
        strength = round(min(0.92, max(0.40, vorp / 10.2)), 2)
        sec = round(max(0.28, strength * 0.65), 2)
        is_spin = any(k in bstyle for k in ("spin", "orthodox", "unorthodox"))
        is_fast = "fast" in bstyle

        if spec == "WICKETKEEPER":
            archetypes = {"WK_BATTER": strength, "PP_OPENER" if p["batting_hand"] == "LHB" else "FINISHER": sec}
        elif spec == "BOWLER":
            if is_spin:
                archetypes = {"QUALITY_SPINNER": strength}
                if "leg" in bstyle or "unorthodox" in bstyle:
                    archetypes["SPIN_AR"] = round(sec * 0.55, 2)
            else:
                if "left arm" in bstyle:
                    archetypes = {"PP_PACER": strength, "DEATH_PACER": sec}
                else:
                    archetypes = {"DEATH_PACER": strength, "PP_PACER": sec}
        elif spec == "ALL-ROUNDER":
            if is_spin:
                archetypes = {"SPIN_AR": strength, "QUALITY_SPINNER": sec}
            elif is_fast:
                archetypes = {"PACE_AR": strength, "FINISHER": sec}
            else:
                archetypes = {"PACE_AR": strength, "SPIN_BASHER_MID": sec}
        else:  # BATTER
            if p["batting_hand"] == "LHB":
                archetypes = {"SPIN_BASHER_MID": strength, "PP_OPENER": sec}
            else:
                archetypes = {"ANCHOR_TOP": strength, "FINISHER": sec}

    # Intrinsic baseline value in Lakhs (never below official reserve price)
    if is_capped:
        raw_val = price * (1.25 + max(0.0, (vorp - 5.5) * 0.68))
        if set_no <= 5:
            raw_val *= 1.32
        if not is_os:
            raw_val *= 1.18  # Indian capped domestic premium
    else:
        # Uncapped players with proven IPL 2026 / IPL track record (e.g. Nitish Rana, Shahrukh Khan, Nehal Wadhera, Abishek Porel)
        if ipl_m >= 30 or ipl_26 >= 6:
            raw_val = max(price, 140 + ipl_m * 3.8 + ipl_26 * 26)
        elif ipl_m >= 5 or ipl_26 >= 2:
            raw_val = max(price, 60 + ipl_m * 4.5 + ipl_26 * 18)
        else:
            raw_val = price * (1.1 + max(0.0, (vorp - 4.0) * 0.45))

    intrinsic_lakhs = max(price, int(round(raw_val / 5.0) * 5))
    # Cap realistic baseline before live scarcity inflation kicks in
    intrinsic_lakhs = min(1450, intrinsic_lakhs)

    # Phase impacts
    v_norm = vorp / 10.0
    pp_imp = round(min(1.0, v_norm * (1.18 if ("PP_OPENER" in archetypes or "PP_PACER" in archetypes) else 0.85)), 3)
    mid_imp = round(min(1.0, v_norm * (1.18 if ("SPIN_BASHER_MID" in archetypes or "QUALITY_SPINNER" in archetypes or "SPIN_AR" in archetypes) else 0.85)), 3)
    death_imp = round(min(1.0, v_norm * (1.18 if ("FINISHER" in archetypes or "DEATH_PACER" in archetypes or "PACE_AR" in archetypes) else 0.85)), 3)
    availability = 0.99 if not is_os else (0.92 if p["nationality"] == "England" else 0.96)

    prefix = re.sub(r"\d+$", "", p["set_code"])
    set_category = SET_CATEGORY_PREFIX.get(prefix, "GENERAL")

    return {
        "lot_number": p["lot_number"],
        "set_number": p["set_number"],
        "set_code": p["set_code"],
        "set_category": set_category,
        "full_name": p["full_name"],
        "nationality": p["nationality"],
        "is_overseas": str(is_os).lower(),
        "is_capped": str(is_capped).lower(),
        "primary_role": primary_role,
        "tactical_archetypes": json.dumps(archetypes),
        "base_price_lakhs": price,
        "vorp_overall": vorp,
        "pp_impact": pp_imp,
        "mid_impact": mid_imp,
        "death_impact": death_imp,
        "availability_factor": availability,
        "intrinsic_value_lakhs": intrinsic_lakhs,
        "age": age,
        "batting_hand": p["batting_hand"],
        "bowling_style": p["bowling_style"],
        "cua": p["cua"],
        "prev_team_2026": p["prev_team_2026"],
        "ipl_total_matches": ipl_m,
        "ipl_2026_matches": ipl_26,
        "state_association": p["state_association"],
    }


def main() -> None:
    lines = [ln for ln in RAW_OFFICIAL_LINES.splitlines() if ln.strip()]
    parsed = [parse_line(ln) for ln in lines]

    assert len(parsed) == 282, f"Expected 282 players, got {len(parsed)}"
    lots = [p["lot_number"] for p in parsed]
    assert lots == list(range(1, 283)), "Lot numbers must be contiguous 1..282"

    ind = sum(1 for p in parsed if not p["is_overseas"])
    os_cnt = sum(1 for p in parsed if p["is_overseas"])
    capped = sum(1 for p in parsed if p["cua"] == "Capped")
    uncapped = sum(1 for p in parsed if p["cua"] == "Uncapped")
    assoc = sum(1 for p in parsed if p["cua"] == "Associate")

    rows = [derive_analytics_profile(p) for p in parsed]
    out_path = Path(__file__).parent / "players_2027_shortlist.csv"
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(
        f"Imported {len(rows)} official IPL 2027 players "
        f"({ind} Indian, {os_cnt} Overseas | {capped} Capped, {uncapped} Uncapped, {assoc} Associate) -> {out_path}"
    )


if __name__ == "__main__":
    main()
