"""Fit sale likelihood and a price band capped at 200 lakh, conditional on sale."""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier, GradientBoostingRegressor
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

from import_auction_training import PDF, ROOT, SOURCES, load_outcomes, normalized

ROLES = ("BATTER", "BOWLER", "ALL_ROUNDER", "WICKETKEEPER")
TEAMS = ("CSK", "DC", "GT", "KKR", "LSG", "MI", "PBKS", "RR", "RCB", "SRH")
MAX_WIDTH = 200
UNSOLD_BELOW = .30
SOLD_ABOVE = .60
QUANTILES = np.array([.05,.10,.15,.20,.25,.30,.35,.40,.45,.50,.55,.60,.65,.70,.75,.80,.85,.90,.95])
PARAMS = dict(n_estimators=90, learning_rate=.045, max_depth=2, min_samples_leaf=15, random_state=27)


def normalize_row(r):
    row=dict(r)
    for k in ("age","base_price_lakhs","set_number","lot_number"): row[k]=int(row[k])
    for k in ("is_capped","is_overseas"):row[k]=str(row[k]).lower()=="true"
    return row


def prepare(rows, season, history):
    max_lot=max(r["lot_number"] for r in rows)
    # A previous auction price is used only when the name/country identifies one player.
    duplicate=Counter((normalized(r["full_name"]),r["nationality"]) for r in rows)
    features, previous=[], []
    for r in rows:
        key=normalized(r["full_name"]),r["nationality"]
        last=history.get(key) if duplicate[key]==1 else None
        previous.append(last)
        group=r["set_code"]
        features.append([math.log1p(r["base_price_lakhs"]),r["is_capped"],r["is_overseas"],
                         season==2025,*[r["primary_role"]==v for v in ROLES],r["age"],
                         r["lot_number"]/max_lot,group.startswith("M"),
                         math.log1p(last[1]) if last else 0,bool(last)])
    return np.array(features,dtype=float),previous


def fit(history, years, season, target):
    previous={}
    x,y,prices,weight=[],[],[],[]
    for year in years:
        rows=history[year]
        z,_=prepare(rows,year,previous)
        for row, feats in zip(rows,z):
            amount=row["sold_price_lakhs"]
            y.append(amount is not None)
            x.append(feats)
            prices.append(amount or 0)
            weight.append(.85**(max(years)-year) * (.65 if year==2025 else 1))
        counts=Counter((normalized(r["full_name"]),r["nationality"]) for r in rows)
        for r in rows:
            key=normalized(r["full_name"]),r["nationality"]
            if counts[key]==1 and r["sold_price_lakhs"] is not None:
                previous[key]=year,r["sold_price_lakhs"]
    xt, last=prepare(target,season,previous)
    x,y,prices,weight=np.array(x),np.array(y),np.array(prices),np.array(weight)
    sale=GradientBoostingClassifier(**PARAMS).fit(x,y,sample_weight=weight).predict_proba(xt)[:,1]
    # Fit absolute log prices; then enforce each upcoming player's reserve floor.
    q=[]
    for level in QUANTILES:
        model=GradientBoostingRegressor(loss="quantile",alpha=float(level),**PARAMS)
        model.fit(x[y],np.log(prices[y]),sample_weight=weight[y])
        q.append(np.exp(model.predict(xt)))
    return sale,np.sort(np.array(q).T,axis=1),last


def band(pred, reserve):
    qs=np.maximum(reserve,pred)
    med=int(round(qs[len(qs)//2]))
    # Prefer the narrowest interval spanning 70% predicted mass. If that cannot
    # fit, choose the 200L window containing the most predicted quantile points.
    margins=[(qs[i+14]-qs[i],qs[i],qs[i+14]) for i in range(len(qs)-14)]
    width,lower,upper=min(margins,key=lambda x:(x[0],abs((x[1]+x[2])/2-med)))
    if math.ceil(upper)-math.floor(lower)>MAX_WIDTH:
        starts={reserve,max(reserve,med-MAX_WIDTH//2)}
        for point in qs:
            starts.update((max(reserve,math.floor(point)),max(reserve,math.ceil(point)-MAX_WIDTH)))
        lower=min(starts,key=lambda lo:(-int(np.sum((qs>=lo)&(qs<=lo+MAX_WIDTH))),abs(lo+MAX_WIDTH/2-med),lo))
        upper=lower+MAX_WIDTH
    lo,hi=max(reserve,math.floor(lower)),math.ceil(upper)
    return [min(hi,max(lo,med)),lo,hi]


def buyer_scores(history,row,years):
    counts,overall=Counter(),Counter()
    for year in years:
        w=.82**(max(years)-year) * (.65 if year==2025 else 1)
        for old in history[year]:
            t=old.get("winning_team")
            if t not in TEAMS: continue
            overall[t]+=w
            if row["primary_role"]==old["primary_role"] and row["is_overseas"]==old["is_overseas"]: counts[t]+=w
    total=sum(overall.values())
    values=[counts[t]+20*overall[t]/total+1 for t in TEAMS]
    return [round(v/sum(values),5) for v in values]


def evidence(history,row,last):
    pool=[p for year,rows in history.items() if year!=2025 for p in rows
          if p["primary_role"]==row["primary_role"] and p["is_capped"]==row["is_capped"]
          and p["is_overseas"]==row["is_overseas"] and
          .65 <= p["base_price_lakhs"]/row["base_price_lakhs"] <= 1.55]
    buys=[p["sold_price_lakhs"] for p in pool if p["sold_price_lakhs"] is not None]
    # Factual player inputs and comparable outcomes; this is not a causal explanation.
    return {"role":row["primary_role"],"group":row["set_code"],"age":row["age"],
            "overseas":row["is_overseas"],"capped":row["is_capped"],"previous_sale":last,
            "peer_count":len(pool),"peer_sold":len(buys),
            "peer_median_lakhs":round(float(np.median(buys))) if buys else None}


def backtest(history):
    years=(2023,2024,2025)
    rows=history[2026]
    prob,pred,_=fit(history,years,2026,rows)
    y=np.array([r["sold_price_lakhs"] is not None for r in rows])
    ps=[band(p,r["base_price_lakhs"]) for p,r in zip(pred,rows)]
    sold_pairs=[(r["sold_price_lakhs"],p) for r,p in zip(rows,ps) if r["sold_price_lakhs"] is not None]
    flags=prob<UNSOLD_BELOW
    likely=prob>=SOLD_ABOVE
    return {"season":2026,"n_shortlisted":len(rows),"n_sold":int(y.sum()),
            "band_hits":sum(lo<=actual<=hi for actual,(_,lo,hi) in sold_pairs),
            "band_median_width_lakhs":int(np.median([p[2]-p[1] for _,p in sold_pairs])),
            "likely_unsold_calls":int(flags.sum()),"likely_unsold_correct":int((flags & ~y).sum()),
            "likely_sold_calls":int(likely.sum()),"likely_sold_correct":int((likely & y).sum()),
            "sale_roc_auc":round(roc_auc_score(y,prob),3),
            "sale_average_precision":round(average_precision_score(y,prob),3),
            "sale_brier":round(brier_score_loss(y,prob),3)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache",type=Path,help="Local official .txt/.html extracts")
    args=parser.parse_args()
    history=load_outcomes(args.cache)
    with (ROOT/"data/players_2027_shortlist.csv").open(newline="") as f:
        target=[normalize_row(row) for row in csv.DictReader(f)]
    years=tuple(history)
    prob,pred,last=fit(history,years,2027,target)
    forecasts={}
    for row,p,q,previous in zip(target,prob,pred,last):
        key=str(row["lot_number"])
        if key in forecasts: raise ValueError(f"Duplicated lot {key}")
        forecasts[key]={"name":row["full_name"],"base":row["base_price_lakhs"],
                        "band":band(q,row["base_price_lakhs"]),"sale_score":round(float(p),4),
                        "team_prior":buyer_scores(history,row,years),"reason":evidence(history,row,previous)}
    output={"version":"2027-preauction-v2","teams":list(TEAMS),"backtest":backtest(history),
            "max_width_lakhs":MAX_WIDTH,"unsold_below":UNSOLD_BELOW,"sold_above":SOLD_ABOVE,
            "sources":{"results":SOURCES,"shortlists":PDF},"lots":forecasts}
    (ROOT/"frontend/src/data/auction_forecasts_2027.json").write_text(json.dumps(output,separators=(",",":"),ensure_ascii=False)+"\n")
    print(output["backtest"])
    print("Predicted likely unsold",sum(r["sale_score"]<UNSOLD_BELOW for r in forecasts.values()))

if __name__=="__main__":
    main()
