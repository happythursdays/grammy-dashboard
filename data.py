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
    per = aoty.groupby(["nomination_id", "work_title", "year"]).size().rename("people").reset_index()
    if per["year"].nunique() == 1:
        return per.rename(columns={"work_title": "period"}).sort_values("people", ascending=False)[["period", "people"]]
    per["period"] = (per["year"] // 10 * 10).astype(str) + "s"
    if per["period"].nunique() == 1:
        per["period"] = per["year"].astype(str)
    return per.groupby("period", as_index=False)["people"].median()


def general_sweeps(credits):
    gf = credits[credits["category_id"].isin(GENERAL) & credits["won"]
                 & credits["credit_role"].isin(PERFORMER_ROLES)]
    gf = gf.drop_duplicates(["person_key", "nomination_id"])
    out = gf.groupby(["person_key", "person", "year"]).agg(
        awards=("category_id", "nunique"),
        categories=("category", lambda s: ", ".join(sorted(set(s)))),
    ).reset_index()
    return out[out["awards"] >= 3].sort_values(["awards", "year"], ascending=[False, False])


GENRES = {"POP": "Pop", "ROCK": "Rock", "RNB": "R&B", "RAP": "Rap", "ALT": "Alternative", "DANCE": "Dance/Electronic"}


def aoty_by_genre(noms):
    genre = noms[noms["category_id"].isin(GENRES)][["ceremony_number", "work_title", "category_id"]]
    genre = genre.drop_duplicates(["ceremony_number", "work_title"])
    aoty = noms[(noms["category_id"] == "AOTY") & (noms["year"] >= 1995)]
    merged = aoty.merge(genre, on=["ceremony_number", "work_title"], how="left", suffixes=("", "_genre"))
    merged["genre"] = merged["category_id_genre"].map(GENRES).fillna("No genre album nomination")
    out = merged.groupby("genre").agg(nominations=("won", "size"), wins=("won", "sum")).reset_index()
    out["rate"] = out["wins"] / out["nominations"]
    return out.sort_values("rate", ascending=False)


def new_artist_later(noms, credits):
    bna = noms[noms["category_id"] == "BNA"][["nomination_id", "ceremony_number", "won"]]
    acts = credits.drop_duplicates(["person_key", "nomination_id"])
    first = acts.merge(bna, on="nomination_id", suffixes=("", "_bna"))[["person_key", "ceremony_number", "won"]]
    later = acts[acts["category_id"] != "BNA"][["person_key", "ceremony_number", "won"]]
    joined = first.merge(later, on="person_key", how="left", suffixes=("", "_later"))
    joined = joined[joined["ceremony_number_later"].isna() | (joined["ceremony_number_later"] > joined["ceremony_number"])]
    out = joined.groupby(["person_key", "won"]).agg(
        nominated_again=("ceremony_number_later", lambda s: s.notna().any()),
        won_again=("won_later", lambda s: s.fillna(False).astype(bool).any()),
    ).reset_index()
    return out.groupby("won")[["nominated_again", "won_again"]].mean()


def newcomer_share(credits):
    acts = credits[credits["credit_role"] == "artist"].drop_duplicates(["person_key", "nomination_id"])
    debut = acts.groupby("person_key")["ceremony_number"].min()
    wins = acts[acts["won"]].assign(newcomer=lambda d: d["person_key"].map(debut) == d["ceremony_number"])
    wins = wins[wins["year"] >= 1970]
    wins["decade"] = (wins["year"] // 10 * 10).astype(str) + "s"
    return wins.groupby("decade", as_index=False)["newcomer"].mean()


def big_night(noms, credits):
    field = noms[noms["category_id"].isin(GENERAL)]
    size = field.groupby(["ceremony_number", "category_id"]).size().rename("nominees").reset_index()
    acts = credits[credits["category_id"].isin(GENERAL) & credits["credit_role"].isin(PERFORMER_ROLES)]
    acts = acts.drop_duplicates(["person_key", "nomination_id"]).merge(size, on=["ceremony_number", "category_id"])
    acts["miss"] = 1 - 1 / acts["nominees"]
    night = acts.groupby(["person_key", "ceremony_number"]).agg(
        categories=("category_id", "nunique"), won=("won", "any"), all_miss=("miss", "prod"))
    night["chance"] = 1 - night["all_miss"]
    out = night.groupby("categories").agg(actual=("won", "mean"), chance=("chance", "mean"), nights=("won", "size"))
    return out.reset_index()


def category_leaders(credits, categories):
    acts = credits[credits["won"] & (credits["credit_role"] == "artist")].drop_duplicates(["person_key", "nomination_id"])
    wins = acts.groupby(["category_id", "person_key", "person"]).size().rename("wins").reset_index()
    best = wins[wins["wins"] == wins.groupby("category_id")["wins"].transform("max")]
    out = best.groupby("category_id").agg(names=("person", list), wins=("wins", "first")).reset_index()
    order = categories.set_index("category_id")
    out["category"] = out["category_id"].map(order["category"].str.replace("Best ", ""))
    out["rank"] = out["category_id"].map({c: i for i, c in enumerate(categories["category_id"])})
    return out.sort_values("rank")


def career(credits, person_key):
    rows = credits[credits["person_key"] == person_key].drop_duplicates("nomination_id")
    by_year = rows.groupby("year").agg(nominations=("nomination_id", "size"), wins=("won", "sum")).cumsum()
    wins_by_category = rows[rows["won"]].groupby("category").size()
    return {
        "years": list(by_year.index),
        "nominations": list(by_year["nominations"]),
        "wins": [int(w) for w in by_year["wins"]],
        "first": int(rows["year"].min()),
        "last": int(rows["year"].max()),
        "first_win": int(rows.loc[rows["won"], "year"].min()) if rows["won"].any() else None,
        "last_win": int(rows.loc[rows["won"], "year"].max()) if rows["won"].any() else None,
        "best": wins_by_category.idxmax() if not wins_by_category.empty else "No wins yet",
    }
