from pathlib import Path

import pandas as pd
import streamlit as st

DATA = Path(__file__).parent / "data"

GENERAL = ["AOTY", "ROTY", "SOTY", "BNA"]
PERFORMER_ROLES = ["artist", "featured artist"]
CREW_ROLES = ["producer", "engineer/mixer", "mastering engineer", "songwriter", "composer"]
ROLE_LABELS = {
    "producer": "Producers",
    "engineer/mixer": "Engineers and mixers",
    "mastering engineer": "Mastering engineers",
    "songwriter": "Songwriters",
}


@st.cache_data
def load():
    noms = pd.read_csv(DATA / "nominations.csv")
    credits = pd.read_csv(DATA / "credits.csv")
    ceremonies = pd.read_csv(DATA / "ceremonies.csv")
    categories = pd.read_csv(DATA / "categories.csv")

    noms["won"] = noms["result"].eq("won")
    noms["year"] = noms["ceremony_year"]
    noms["nominee"] = noms["work_title"].fillna(noms["performing_artists"])

    credits = credits.merge(
        noms[["nomination_id", "year", "ceremony_number", "category_id", "category",
              "won", "result", "work_title", "performing_artists"]],
        on="nomination_id",
    )
    credits["person_key"] = credits["entity_id"].fillna("name:" + credits["name_key"])
    credits["person"] = credits["wikipedia_title"].fillna(credits["credited_name"])
    credits["person"] = credits["person"].str.replace(r" \(.*\)$", "", regex=True)
    names = credits.groupby("person_key")["person"].agg(lambda s: s.mode().iat[0])
    credits["person"] = credits["person_key"].map(names)

    return noms, credits, ceremonies, categories


def in_years(df, years):
    return df[df["year"].between(*years)]


def people_table(credits, roles=None):
    df = credits if roles is None else credits[credits["credit_role"].isin(roles)]
    df = df.drop_duplicates(["person_key", "nomination_id"])
    out = df.groupby(["person_key", "person"]).agg(
        nominations=("nomination_id", "nunique"),
        wins=("won", "sum"),
        first_year=("year", "min"),
        last_year=("year", "max"),
    )
    first_win = df[df["won"]].groupby("person_key")["year"].min().rename("first_win")
    out = out.reset_index().merge(first_win, on="person_key", how="left")
    out["wins"] = out["wins"].astype(int)
    return out


def credits_per_album(credits):
    aoty = credits[credits["category_id"] == "AOTY"]
    per = aoty.groupby(["nomination_id", "year"]).size().rename("people").reset_index()
    per["decade"] = (per["year"] // 10 * 10).astype(str) + "s"
    return per.groupby("decade", as_index=False)["people"].median()


def general_sweeps(credits):
    gf = credits[credits["category_id"].isin(GENERAL) & credits["won"]
                 & credits["credit_role"].isin(PERFORMER_ROLES)]
    gf = gf.drop_duplicates(["person_key", "nomination_id"])
    out = gf.groupby(["person_key", "person", "year"]).agg(
        awards=("category_id", "nunique"),
        categories=("category", lambda s: ", ".join(sorted(set(s)))),
    ).reset_index()
    return out[out["awards"] >= 3].sort_values(["awards", "year"], ascending=[False, False])
