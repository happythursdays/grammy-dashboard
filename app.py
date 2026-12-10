from pathlib import Path
from urllib.parse import quote

import pandas as pd
import streamlit as st

import charts
from data import (CREW_ROLES, GENERAL, PERFORMER_ROLES, ROLE_LABELS, aoty_by_genre, big_night, credits_per_album,
                  career, category_leaders, general_sweeps, load, new_artist_later, newcomer_share, people_table)

DATA_URL = "https://www.kaggle.com/datasets/kaitoland/grammy-awards-nominations-winners-and-credits"
LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"

st.set_page_config(page_title="Grammy Insights", layout="wide", initial_sidebar_state="collapsed")
st.markdown(f"<style>{(Path(__file__).parent / 'styles.css').read_text()}</style>", unsafe_allow_html=True)

noms, credits, ceremonies, categories = load()
YEARS = sorted(noms["year"].unique())
CATS = ["All"] + list(categories["category"])
FIELDS = ["All", "General Field", "Genre album"]
ERAS = ["All time"] + [f"{d}s" for d in range(2020, 1949, -10)] + ["Custom"]


def choice_param(name, options):
    value = st.query_params.get(name, options[0])
    return value if value in options else options[0]


def kpi_strip(items):
    cells = []
    for label, value, context, spark in items:
        cells.append(
            f'<div class="cell"><div class="label">{label}</div><div class="row"><div class="value">{value}</div>'
            f'<div class="spark">{spark}</div></div><div class="context">{context}</div></div>'
        )
    st.markdown(f'<div class="strip">{"".join(cells)}</div>', unsafe_allow_html=True)


def card(key, title, note=None):
    box = st.container(border=True, key=f"card-{key}")
    box.markdown(f'<div class="card-title">{title}</div>' + (f'<div class="card-note">{note}</div>' if note else ""),
                 unsafe_allow_html=True)
    return box


def takeaway(box, text):
    box.markdown(f'<div class="takeaway"><b>Takeaway</b>{text}</div>', unsafe_allow_html=True)


def plot(box, fig):
    box.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def page_head(question, answer):
    st.markdown(f'<div class="question">{question}</div><div class="answer">{answer}</div>', unsafe_allow_html=True)


def year_range(era, start, end):
    if era == "All time":
        return YEARS[0], YEARS[-1]
    if era == "Custom":
        return min(start, end), max(start, end)
    first = int(era[:4])
    return first, first + 9


def period_label(era, start, end):
    if era == "Custom":
        return f"{start}–{end}" if start != end else str(start)
    return era


def year_param(name, default):
    value = st.query_params.get(name, "")
    return int(value) if value.isdigit() and int(value) in YEARS else default


def toolbar():
    left, right = st.columns([3, 2], vertical_alignment="top")
    with left:
        era = st.pills("Years", ERAS, default=choice_param("era", ERAS), key="era") or "All time"
        start, end = YEARS[0], YEARS[-1]
        if era == "Custom":
            with st.container(key="custom-range", horizontal=True):
                start = st.selectbox("From", YEARS, index=YEARS.index(year_param("from", 2010)), key="from")
                end = st.selectbox("To", YEARS, index=YEARS.index(year_param("to", 2015)), key="to")
        st.markdown('<div class="hint">By the year each ceremony was held. A ceremony honors music released the year before.</div>',
                    unsafe_allow_html=True)
    with right, st.container(key="actions"):
        a, b, c = st.columns(3)
        with a:
            with st.popover("Filters", use_container_width=True):
                category = st.selectbox("Category", CATS, index=CATS.index(choice_param("cat", CATS)))
                field = st.selectbox("Field", FIELDS, index=FIELDS.index(choice_param("field", FIELDS)))
        params = {"era": era, "cat": category, "field": field}
        if era == "Custom":
            params.update({"from": min(start, end), "to": max(start, end)})
        st.query_params.clear()
        st.query_params.update(params)
        with b:
            with st.popover("Share", use_container_width=True):
                st.caption("This link opens the dashboard with your current filters.")
                st.code(st.context.url + "?" + "&".join(f"{k}={quote(str(v))}" for k, v in st.query_params.items()),
                        language=None)
    return era, start, end, category, field, c


def filtered(first, last, category, field):
    n = noms[noms["year"].between(first, last)]
    if category != "All":
        n = n[n["category"] == category]
    if field != "All":
        n = n[n["field_group"] == field]
    return n, credits[credits["nomination_id"].isin(n["nomination_id"])]


def apply_filters():
    era, start, end, category, field, dl_slot = toolbar()
    first, last = year_range(era, start, end)
    n, c = filtered(first, last, category, field)
    previous = None
    span = last - first + 1
    if era != "All time" and first - span >= YEARS[0]:
        before = f"{first - 10}s" if era != "Custom" else period_label("Custom", first - span, first - 1)
        previous = (before, *filtered(first - span, first - 1, category, field))
    extra = [x for x in (category, field) if x != "All"]
    if extra:
        st.markdown('<div class="chips">' + "".join(f"<span>{x}</span>" for x in extra) + "</div>", unsafe_allow_html=True)
    with dl_slot:
        st.download_button("Download", n.drop(columns=["won", "year", "nominee"]).to_csv(index=False),
                           "grammy_nominations_filtered.csv", "text/csv", key="download", use_container_width=True)
    return n, c, period_label(era, first, last), previous


def change(now, before, label):
    if not before:
        return ""
    diff = (now - before) / before
    arrow = "▲" if diff > 0.005 else "▼" if diff < -0.005 else "■"
    return f'<span class="delta">{arrow} {abs(diff):.0%} per ceremony vs {label}</span>'


def per_ceremony(frame, column=None):
    ceremonies_held = frame["ceremony_number"].nunique()
    total = len(frame) if column is None else frame[column].sum()
    return total / ceremonies_held if ceremonies_held else 0


CREDIT_RULE_NOTE = ("People credited jumps at the 2022 and 2023 ceremonies. For those two years, Album of the Year "
                    "nominations went to everyone who worked on a nominated album. From 2024, a person needed at least "
                    "20% of the album's playing time.")


def empty_state(text):
    st.markdown(f'<div class="empty"><b>Nothing to show yet</b><br>{text}</div>', unsafe_allow_html=True)


def overview():
    if N.empty:
        return empty_state("No nominations match these filters. Pick other years or set Category to All.")
    people = people_table(C).sort_values(["wins", "nominations"], ascending=False)
    leaders = people[people["wins"] == people["wins"].max()]
    most_nom = people.sort_values("nominations", ascending=False).iloc[0]
    per_year = N.groupby("ceremony_number", as_index=False).agg(n=("nomination_id", "size"), w=("won", "sum"))
    per_year = per_year.merge(ceremonies[["ceremony_number", "ceremony_date", "ceremony_year"]], on="ceremony_number")
    per_year["year"] = per_year["ceremony_year"]
    credited = C.groupby("year")["person_key"].nunique()
    lead = " and ".join(leaders["person"].head(2))
    verb, each = ("lead", " each") if len(leaders) > 1 else ("leads", "")

    page_head("Who wins the Grammys?",
              f"{lead} {verb} with {leaders['wins'].iloc[0]} wins{each}. The most-nominated name is "
              f"{most_nom['person']}, with {most_nom['nominations']} nominations.")

    last, avg = per_year["n"].iloc[-1], per_year["n"].mean()
    label, PN, PC = PREV if PREV else ("", None, None)
    held = N["ceremony_number"].nunique()
    so_far = f" ({held} ceremonies so far)" if era == "2020s" else ""
    kpi_strip([
        ("Nominations", f"{len(N):,}", (change(per_ceremony(N), per_ceremony(PN), label) if PREV else "")
         + (f"<b>{last}</b> at the latest ceremony, vs <b>{avg:.0f}</b> on average{so_far}" if held > 1
            else f"Across {N['category_id'].nunique()} categories"), charts.sparkline(per_year["n"])),
        ("Awards given", f"{int(N['won'].sum()):,}",
         (change(per_ceremony(N, "won"), per_ceremony(PN, "won"), label) if PREV else "")
         + f"Win rate <b>{N['won'].mean():.0%}</b> of nominations", charts.sparkline(per_year["w"])),
        ("Most wins", lead, f"<b>{leaders['wins'].iloc[0]}</b> wins{each}, across every role", ""),
        ("People and acts credited", f"{C['person_key'].nunique():,}",
         (change(credited.mean(), PC.groupby("year")["person_key"].nunique().mean(), label) if PREV else "")
         + f"<b>{credited.iloc[-1]}</b> at the latest ceremony", charts.sparkline(credited)),
    ])
    if N["ceremony_number"].isin([64, 65]).any():
        st.caption(CREDIT_RULE_NOTE)

    if held == 1:
        per_cat = N.groupby("category").size().rename("n").reset_index().sort_values("n", ascending=False)
        per_cat["category"] = per_cat["category"].str.replace("Best ", "")
        box = card("per-year", f"Nominations by category, {era}",
                   "How many nominees each award had at this ceremony.")
        plot(box, charts.hbar(per_cat, "category", "n", "<b>%{y}</b><br>%{x} nominations", top=len(per_cat)))
        biggest = per_cat.iloc[0]
        takeaway(box, f"{biggest['category']} had the most nominees ({biggest['n']}). "
                      "More nominees means each one has a smaller chance of winning.")
    else:
        box = card("per-year", "Nominations per ceremony",
                   "The field grows when genre awards are added (1990s) and the Big Four take more nominees (2019 on).")
        plot(box, charts.columns(pd.to_datetime(per_year["ceremony_date"]), per_year["n"], "<b>%{x|%b %Y}</b><br>%{y} nominations",
                                 labels=False, height=250))
        first, last = per_year.iloc[0], per_year.iloc[-1]
        growth = last["n"] / first["n"]
        if growth >= 1.5:
            takeaway(box, f"The {last['year']} ceremony had {last['n']} nominations in these categories, "
                          f"{growth:.1f} times as many as the first ceremony shown ({first['year']}). More nominees means each one has a smaller chance of winning.")
        elif growth > 1:
            takeaway(box, f"The field grew from {first['n']} nominations in {first['year']} to {last['n']} in {last['year']}. "
                          "More nominees means each one has a slightly smaller chance of winning.")

    a, b = st.columns([1, 1])
    with a:
        box = card("top-all", "Most wins, counting every role",
                   "Dark bars are wins, light bars are all nominations.")
        plot(box, charts.wins_and_noms(people))
        rate = people.head(10)
        rate = rate.assign(r=rate["wins"] / rate["nominations"]).sort_values("r")
        takeaway(box, f"{most_nom['person']} has the most nominations ({most_nom['nominations']}) but turned "
                      f"{most_nom['wins'] / most_nom['nominations']:.0%} of them into wins. Among the top ten, "
                      f"{rate.iloc[-1]['person']} has the best rate ({rate.iloc[-1]['r']:.0%}).")
    with b:
        if era == "All time":
            d = N.assign(decade=(N["year"] // 10 * 10).astype(str) + "s")
            pivot = d.pivot_table(index="category_id", columns="decade", values="nomination_id", aggfunc="count")
            pivot = pivot.reindex([c for c in categories["category_id"] if c in pivot.index])
            pivot.index = pivot.index.map(categories.set_index("category_id")["category"].str.replace("Best ", ""))
            box = card("heat", "Nominations by category and decade", "Darker cells have more nominations. Blank means not awarded yet.")
            plot(box, charts.heatmap(pivot, "<b>%{y}</b>, %{x}<br>%{z} nominations"))
            takeaway(box, "Until the 1990s only the four general awards existed. The genre album awards arrived between "
                          "1991 and 2005, which is why the field roughly doubled.")
        else:
            leaders = category_leaders(C, categories)
            box = card("leaders", f"Top winner in each category, {era}", "The performer with the most wins in each award in these years, or the latest winner if nobody won twice.")
            rows = []
            latest = N[N["won"]].sort_values("year").groupby("category_id")["performing_artists"].last()
            for _, r in leaders.iterrows():
                if r["wins"] > 1:
                    names = " and ".join(r["names"][:2]) + (f" +{len(r['names']) - 2} more" if len(r["names"]) > 2 else "")
                    rows.append(f'<div class="sweep"><span class="n">{r["wins"]}</span><b>{names}</b><small>{r["category"]}</small></div>')
                else:
                    note = "" if held == 1 else "No repeat winner. Latest: "
                    rows.append(f'<div class="sweep"><span class="n none">1</span><span class="muted">{note}'
                                f'{latest.get(r["category_id"], "")}</span><small>{r["category"]}</small></div>')
            box.markdown("".join(rows) or "No winners in these years.", unsafe_allow_html=True)
            repeat = leaders[leaders["wins"] > 1]
            if held == 1:
                takeaway(box, f"{len(leaders)} awards went to {leaders['names'].explode().nunique()} different performers at this ceremony.")
            elif repeat.empty:
                takeaway(box, "No performer won the same award twice in these years. Every category went to someone new each time.")
            else:
                top = repeat.sort_values("wins", ascending=False).iloc[0]
                takeaway(box, f"{len(repeat)} of {len(leaders)} categories had a repeat winner in these years. The strongest hold was "
                              f"{' and '.join(top['names'][:2])} in {top['category']}, with {top['wins']} wins.")


def big_four():
    gf = N[N["category_id"].isin(GENERAL)]
    gc = C[C["category_id"].isin(GENERAL)]
    if gf.empty:
        return empty_state("These filters leave out the Big Four. Set Category to All, or pick Album, Record or Song of the Year, or Best New Artist.")
    performers = people_table(gc, PERFORMER_ROLES).sort_values(["wins", "nominations"], ascending=False)
    sweeps = general_sweeps(gc)
    top = performers.iloc[0]
    size = gf.groupby(["ceremony_number", "category_id"]).size().groupby("ceremony_number").mean()

    page_head("Who dominates the biggest awards?",
              f"{top['person']} has the most Big Four wins, with {top['wins']} from {top['nominations']} nominations. "
              f"{len(sweeps)} performers have won three or more on the same night.")
    kpi_strip([
        ("Big Four awards", int(gf["won"].sum()),
         (change(per_ceremony(gf, "won"), per_ceremony(PREV[1][PREV[1]["category_id"].isin(GENERAL)], "won"), PREV[0])
          if PREV else "")
         + f"From <b>{len(gf):,}</b> nominations", ""),
        ("Same-night sweeps", len(sweeps), "Three or more Big Four wins in one night", ""),
        ("Most Big Four wins", top["person"], f"<b>{top['wins']}</b> of {top['nominations']} nominations", ""),
        ("Nominees per category", f"{size.iloc[-1]:.0f}",
         f"Up from <b>{size.iloc[0]:.0f}</b> at the first ceremony shown" if size.iloc[-1] > size.iloc[0] else
         "Same as at the first ceremony shown" if len(size) > 1 and size.iloc[-1] == size.iloc[0] else
         f"Down from <b>{size.iloc[0]:.0f}</b> at the first ceremony shown" if len(size) > 1 else "At this ceremony",
         charts.sparkline(size)),
    ])

    a, b = st.columns([3, 2])
    with a:
        box = card("bf-top", "Top performers in the Big Four", "Dark bars are wins, light bars are all nominations.")
        plot(box, charts.wins_and_noms(performers))
        avg = performers["wins"].sum() / performers["nominations"].sum()
        takeaway(box, f"A typical Big Four nomination wins {avg:.0%} of the time. {top['person']} won "
                      f"{top['wins'] / top['nominations']:.0%} of theirs.")
    with b:
        box = card("bf-sweeps", "Same-night sweeps", "Number of Big Four awards won in one night.")
        rows = [f'<div class="sweep"><span class="n">{r["awards"]}</span><b>{r["person"]}</b> · {r["year"]}'
                f'<small>{r["categories"]}</small></div>' for _, r in sweeps.iterrows()]
        box.markdown("".join(rows[:6]) or "No sweeps in these years.", unsafe_allow_html=True)
        if not sweeps.empty and era == "All time":
            recent = int((sweeps["year"] >= 2000).sum())
            takeaway(box, f"{recent} of the {len(sweeps)} sweeps happened in 2000 or later, even though the Big Four "
                          "now have more nominees to beat.")
        if len(rows) > 6:
            with box.expander(f"Show all {len(rows)}"):
                st.markdown("".join(rows[6:]), unsafe_allow_html=True)

    box = card("bf-winners", "Every winner", "Pick a category to see its full history.")
    cat = box.segmented_control("Category", sorted(gf["category"].unique()), default=sorted(gf["category"].unique())[0],
                                key="bf-cat", label_visibility="collapsed") or sorted(gf["category"].unique())[0]
    w = gf[(gf["category"] == cat) & gf["won"]].sort_values("year", ascending=False)
    w = w.assign(year=w["year"].astype(str))
    columns = ["year", "nominee"] if cat == "Best New Artist" else ["year", "nominee", "performing_artists"]
    box.dataframe(w[columns], hide_index=True, use_container_width=True, height=min(300, 35 * (len(w) + 1) + 3),
                  column_config={"year": st.column_config.TextColumn("Year", width="small"),
                                 "nominee": st.column_config.TextColumn("Winner", width="large"),
                                 "performing_artists": st.column_config.TextColumn("Performed by", width="large")})


def behind_the_scenes():
    if C[C["credit_role"].isin(CREW_ROLES)].empty:
        return empty_state("Producer, engineer and songwriter credits exist only for Album, Record and Song of the Year. Pick one of those, or set Category to All.")
    head = st.container()
    role = st.segmented_control("Role", list(ROLE_LABELS), default="engineer/mixer", format_func=ROLE_LABELS.get,
                                key="role", label_visibility="collapsed") or "engineer/mixer"
    table = people_table(C, [role]).sort_values(["wins", "nominations"], ascending=False)
    if table.empty:
        return empty_state("No credits for this role with these filters. Try another role or other years.")
    per = credits_per_album(C)
    one_year = C["year"].nunique() == 1
    most = table.sort_values("nominations", ascending=False).iloc[0]
    best = table.iloc[0]

    same = most["person_key"] == best["person_key"]
    with head:
        page_head("Who's behind the winning records?",
                  f"Among {ROLE_LABELS[role].lower()}, {most['person']} is both the most nominated ({most['nominations']}) "
                  f"and the biggest winner ({most['wins']})." if same else
                  f"Among {ROLE_LABELS[role].lower()}, {most['person']} is the most nominated ({most['nominations']}), "
                  f"and {best['person']} has the most wins ({best['wins']}).")
    steady = table[table["nominations"] >= 5].assign(rate=lambda t: t["wins"] / t["nominations"])
    steady = steady.sort_values(["rate", "wins"], ascending=False)
    second = (("Best win rate", steady.iloc[0]["person"],
               f"<b>{steady.iloc[0]['rate']:.0%}</b> of {steady.iloc[0]['nominations']} nominations (5 or more)", "")
              if same and not steady.empty else
              ("Most wins", best["person"], f"<b>{best['wins']}</b> wins from {best['nominations']} nominations", ""))
    kpi_strip([
        ("Most nominated", most["person"], f"<b>{most['nominations']}</b> nominations, {most['wins']} wins", ""),
        second,
        (f"{ROLE_LABELS[role]} credited", f"{len(table):,}", f"<b>{(table['wins'] > 0).sum():,}</b> have won at least once", ""),
        ("Names per album nominee", "–" if per.empty else int(per["people"].median() if one_year else per["people"].iloc[-1]),
         "" if per.empty else f"Median across {len(per)} Album of the Year nominees" if one_year else
         f"Median {period(per['period'].iloc[-1])}, vs <b>{per['people'].iloc[0]:.0f}</b> {period(per['period'].iloc[0])}",
         "" if per.empty or one_year else charts.sparkline(per["people"])),
    ])

    a, b = st.columns([3, 2])
    with a:
        box = card("bts-top", f"{ROLE_LABELS[role]} with the most wins", "Dark bars are wins, light bars are all nominations.")
        plot(box, charts.wins_and_noms(table))
        never = (table["wins"] == 0).mean()
        takeaway(box, f"{never:.0%} of credited {ROLE_LABELS[role].lower()} have never won in these categories. "
                      "A few names collect most of the awards.")
    with b:
        if one_year:
            box = card("bts-album", "Names on each album", "People credited on each Album of the Year nominee at this ceremony.")
            if not per.empty:
                plot(box, charts.hbar(per, "period", "people", "<b>%{y}</b><br>%{x} names", top=len(per)))
                takeaway(box, f"{per['period'].iloc[0]} credits the most people ({per['people'].iloc[0]}), "
                              f"against {per['people'].iloc[-1]} for {per['period'].iloc[-1]}.")
        else:
            grew = len(per) > 1 and per["people"].iloc[-1] >= 1.5 * per["people"].iloc[0]
            box = card("bts-album", "More names on every album" if grew else "Names per album",
                       "Median people credited per Album of the Year nominee. Bigger teams and credit rule changes both play a part.")
            if not per.empty:
                plot(box, charts.columns(per["period"], per["people"].round(0), "<b>%{x}</b><br>Median %{y:.0f} names", height=300))
                if len(per) > 1:
                    takeaway(box, f"An album nominee {period(per['period'].iloc[-1])} credits a median of {per['people'].iloc[-1]:.0f} people, "
                                  f"against {per['people'].iloc[0]:.0f} {period(per['period'].iloc[0])}."
                                  + (" Album of the Year is now a team award." if grew else ""))
        if C["ceremony_number"].isin([64, 65]).any():
            box.caption(CREDIT_RULE_NOTE)

    with st.expander(f"See all {len(table):,} {ROLE_LABELS[role].lower()}"):
        t = table.assign(rate=(100 * table["wins"] / table["nominations"]).round())
        st.dataframe(t[["person", "nominations", "wins", "rate", "first_year", "last_year"]], hide_index=True,
                     use_container_width=True, height=360,
                     column_config={"person": "Name", "nominations": "Nominations", "wins": "Wins",
                                    "rate": st.column_config.ProgressColumn("Win rate", format="%d%%", min_value=0, max_value=100),
                                    "first_year": st.column_config.NumberColumn("First", format="%d"),
                                    "last_year": st.column_config.NumberColumn("Latest", format="%d")})


def never_won():
    group = st.segmented_control("Show", ["Performers", "Behind the scenes"], default="Performers", key="nw-group") or "Performers"
    table = people_table(C, PERFORMER_ROLES if group == "Performers" else CREW_ROLES)
    if table.empty:
        return empty_state("No names match these filters. Try other years.")
    zero = table[table["wins"] == 0].sort_values(["nominations", "last_year"], ascending=False)
    waited = table.dropna(subset=["first_win"]).copy()
    waited["first_win"] = waited["first_win"].astype(int)
    waited["wait"] = waited["first_win"] - waited["first_year"]
    waited = waited[waited["wait"] > 0].sort_values(["wait", "nominations"], ascending=False)
    first_try = int((table["first_win"] == table["first_year"]).sum())
    if zero.empty or waited.empty:
        return empty_state("Not enough names in these years to compare. Try a wider range.")
    z, w = zero.iloc[0], waited.iloc[0]

    page_head("Who keeps missing out?",
              f"{z['person']} has {z['nominations']} nominations without a win. "
              f"{w['person']} waited {w['wait']} years for a first win.")
    kpi_strip([
        ("Most nominations, no win", z["person"], f"<b>{z['nominations']}</b> nominations", ""),
        ("Five or more, no win", int((zero["nominations"] >= 5).sum()), f"{group.lower()} still waiting", ""),
        ("Longest wait", w["person"], f"<b>{w['wait']}</b> years, {w['first_year']} to {w['first_win']}", ""),
        ("Won on first try", first_try, f"<b>{first_try / len(table):.0%}</b> of {len(table):,} names", ""),
    ])
    st.caption("Only the ten categories in this dataset are counted. Many of these names have won Grammys in other "
               "categories, and a band's wins are not counted for its members.")

    a, b = st.columns(2)
    with a:
        box = card("nw-zero", "Most nominations without a win")
        plot(box, charts.hbar(zero, "person", "nominations", "<b>%{y}</b><br>%{x} nominations, no wins"))
        active = int((zero.head(10)["last_year"] >= 2020).sum())
        takeaway(box, f"{active} of these ten were nominated in 2020 or later, so their wait may not be over.")
    with b:
        box = card("nw-wait", "The longest waits", "Years from a first nomination to a first win.")
        plot(box, charts.hbar(waited[["person", "wait", "first_year", "first_win"]], "person", "wait",
                              "<b>%{y}</b><br>First nominated %{customdata[2]}, first win %{customdata[3]}<br>%{x} years"))
        takeaway(box, f"For winners who didn't win at their first nomination, the median wait was "
                      f"{waited['wait'].median():.0f} years. Waits of 20 years or more, like these, are rare.")


def patterns():
    page_head("What the data says",
              "Four patterns across 68 ceremonies. They describe what happened, not why, and only cover these ten categories.")
    genre = aoty_by_genre(noms)
    rap = genre[genre["genre"] == "Rap"].iloc[0]
    later = new_artist_later(noms, credits)
    newcomers = newcomer_share(credits)
    night = big_night(noms, credits)
    four = night[night["categories"] == 4].iloc[0]

    a, b = st.columns(2)
    with a:
        box = card("p-rap", "Rap albums rarely win Album of the Year",
                   "Album of the Year nominees since 1995, grouped by the genre album award they were also nominated for.")
        plot(box, charts.rate_bars(genre, "genre", "Rap"))
        takeaway(box, f"{rap['nominations']} rap albums have been nominated for Album of the Year and {rap['wins']} won, "
                      f"a {rap['rate']:.0%} rate. At the roughly 20% rate of pop and rock, about "
                      f"{rap['nominations'] * 0.2:.0f} wins would be expected. The data can't say whether voters, "
                      "campaigns or something else explains the gap.")
    with b:
        box = card("p-bna", "The Best New Artist curse doesn't hold up",
                   "What happened after a Best New Artist nomination, in any of the ten categories.")
        plot(box, charts.paired_bars(["Nominated again", "Won again"],
                                     [later.loc[True, "nominated_again"], later.loc[True, "won_again"]],
                                     [later.loc[False, "nominated_again"], later.loc[False, "won_again"]],
                                     ["Best New Artist winners", "Nominees who lost"]))
        takeaway(box, f"{later.loc[True, 'nominated_again']:.0%} of winners came back with another nomination, "
                      f"against {later.loc[False, 'nominated_again']:.0%} of the acts who lost. Winning was followed by "
                      "more success, not less. Winners may simply have been stronger acts to begin with.")

    a, b = st.columns(2)
    with a:
        box = card("p-new", "Fewer awards go to first-time nominees",
                   "Share of performer wins that came at the act's first nomination in these categories, by decade.")
        plot(box, charts.percent_line(newcomers["decade"], newcomers["newcomer"], "<b>%{x}</b><br>%{y:.0%} first-timers"))
        takeaway(box, f"In the 1970s and 80s, about {newcomers['newcomer'].iloc[:2].mean():.0%} of performer wins went to "
                      f"first-time nominees. Since the 1990s it has been closer to {newcomers['newcomer'].iloc[2:].mean():.0%}. "
                      "Part of this is the 1990s genre awards, which established acts tend to win.")
    with b:
        box = card("p-night", "A big night only snowballs at the very top",
                   "Chance of winning at least one Big Four award, by how many of the four a performer was nominated in that night.")
        plot(box, charts.actual_vs_chance(night))
        takeaway(box, f"Up to three nominations, performers win about as often as chance predicts. Nominated in all four, "
                      f"they won at least one {four['actual']:.0%} of the time against {four['chance']:.0%} by chance. "
                      f"That's only {int(four['nights'])} cases, so treat it as a hint, not a rule.")


def period(p):
    return f"in the {p}" if p.endswith("s") else f"in {p}"


def plain(text):
    text = text.fillna("").str.replace("[’‘]", "'", regex=True).str.replace("[“”]", '"', regex=True)
    return text.str.normalize("NFKD").str.encode("ascii", "ignore").str.decode("ascii").str.lower()


RESULT_LABELS = {"won": "Won", "nominated": "Nominated", "won_revoked": "Won, later revoked", "withdrawn": "Withdrawn"}


def compare():
    page_head("How do they compare?", "Pick up to four names to see their careers side by side, across all 68 ceremonies.")
    everyone = people_table(credits)
    everyone = everyone[everyone["nominations"] >= 2].sort_values("nominations", ascending=False)
    labels = dict(zip(everyone["person_key"], everyone["person"]))
    by_name = dict(zip(everyone["person"], everyone["person_key"]))
    starters = [by_name[n] for n in ["U2", "Adele", "Billie Eilish", "Taylor Swift"] if n in by_name]

    picked = st.multiselect("Pick up to 4 names: performers, producers, engineers or songwriters", list(labels),
                            default=starters, max_selections=4, format_func=labels.get, key="compare-people",
                            placeholder="Type a name")
    if not picked:
        return empty_state("Type a name above to start comparing. Anyone with two or more nominations is listed.")

    colors = st.session_state.setdefault("compare-colors", {})
    for key in list(colors):
        if key not in picked:
            del colors[key]
    for key in picked:
        if key not in colors:
            colors[key] = next(c for c in charts.COMPARE if c not in colors.values())

    people = [dict(career(credits, key), name=labels[key], color=colors[key]) for key in picked]
    winners = [p for p in people if p["first_win"]]
    if len(winners) >= 2:
        pace = sorted(winners, key=lambda p: p["wins"][-1] / (p["last_win"] - p["first"] + 1), reverse=True)
        fast, slow = pace[0], pace[-1]
        answer = (f"{fast['name']} reached {fast['wins'][-1]} wins in {fast['last_win'] - fast['first']} years. "
                  f"{slow['name']} took {slow['last_win'] - slow['first']} years to reach {slow['wins'][-1]}.")
    elif len(people) == 1:
        p = people[0]
        answer = f"{p['name']} has {p['wins'][-1]} wins from {p['nominations'][-1]} nominations since {p['first']}."
    else:
        answer = "Add another name with at least one win to compare how fast they got there."
    st.markdown(f'<div class="answer">{answer}</div>', unsafe_allow_html=True)

    measure = st.segmented_control("Show", ["Wins", "Nominations"], default="Wins", key="compare-measure") or "Wins"
    box = card("compare-chart", f"{measure} over the years",
               f"Each line steps up when that person gets {'a win' if measure == 'Wins' else 'a nomination'}. "
               "Lines run from their first to their latest nomination.")
    plot(box, charts.career_steps(people, measure.lower()))

    table = [{"Name": p["name"], "Nominations": p["nominations"][-1], "Wins": p["wins"][-1],
              "Win rate": round(100 * p["wins"][-1] / p["nominations"][-1]), "First nominated": str(p["first"]),
              "Latest": str(p["last"]), "Most wins in": p["best"]} for p in people]
    box = card("compare-table", "Side by side")
    box.dataframe(table, hide_index=True, use_container_width=True,
                  column_config={"Win rate": st.column_config.ProgressColumn("Win rate", format="%d%%", min_value=0, max_value=100),
                                 "First nominated": st.column_config.TextColumn("First nominated", width="small"),
                                 "Latest": st.column_config.TextColumn("Latest", width="small")})
    if len(people) > 1:
        best = max(people, key=lambda p: p["wins"][-1] / p["nominations"][-1])
        most = max(people, key=lambda p: p["nominations"][-1])
        text = f"{best['name']} has the best win rate here ({best['wins'][-1] / best['nominations'][-1]:.0%})."
        if most is not best:
            text += (f" {most['name']} has the most nominations ({most['nominations'][-1]}) and turned "
                     f"{most['wins'][-1] / most['nominations'][-1]:.0%} of them into wins.")
        takeaway(box, text)


def explore():
    page_head("Explore every nomination", "Search by title or name, or show only the winners. The filters at the top still apply.")
    search_col, result_col = st.columns([3, 2], vertical_alignment="bottom")
    q = search_col.text_input("Search", placeholder="Search an artist, album, song, producer or year").strip()
    shown = result_col.segmented_control("Show", ["All", "Winners", "Not winners"], default="All", key="ex-result") or "All"

    view = N.copy()
    if shown == "Winners":
        view = view[view["won"]]
    elif shown == "Not winners":
        view = view[~view["won"]]
    if q.isdigit():
        view = view[view["year"] == int(q)]
    elif q:
        q = plain(pd.Series([q])).iloc[0]
        in_titles = (plain(view["nominee"]).str.contains(q, regex=False)
                     | plain(view["performing_artists"]).str.contains(q, regex=False))
        in_credits = C[plain(C["person"]).str.contains(q, regex=False)]["nomination_id"]
        view = view[in_titles | view["nomination_id"].isin(in_credits)]
    if view.empty:
        return empty_state("Nothing matches that search. Check the spelling, or set Show to All.")

    noun = "nomination" if len(view) == 1 else "nominations"
    st.caption(f"{len(view):,} {noun}, {int(view['won'].sum()):,} won")
    view = view.assign(result=view["result"].map(RESULT_LABELS).fillna(view["result"]), year_text=view["year"].astype(str))
    st.dataframe(view.sort_values(["year", "category_id", "nominee_order"], ascending=[False, True, True])[
        ["year_text", "category", "nominee", "performing_artists", "result"]],
        hide_index=True, use_container_width=True, height=min(560, 35 * (len(view) + 1) + 3),
        column_config={"year_text": st.column_config.TextColumn("Year", width="small"),
                       "category": st.column_config.TextColumn("Category", width="medium"),
                       "nominee": st.column_config.TextColumn("Nominee", width="large"),
                       "performing_artists": st.column_config.TextColumn("Performed by", width="medium"),
                       "result": st.column_config.TextColumn("Result", width="small")})


def about():
    page_head("About the data", "Where the numbers come from and how the odd cases are counted.")
    box = card("about", "Sources and method")
    box.markdown(f"""
**Source.** [Grammy Awards: Nominations, Winners & Credits]({DATA_URL}) by kaitoland on Kaggle, built from English
Wikipedia (CC BY-SA 4.0) and Wikidata (CC0), with article revisions read on Nov 9, 2026. This dashboard and its copy
of the data are shared under the same [CC BY-SA 4.0]({LICENSE_URL}) license.

**What's covered.** Ten categories: Album, Record and Song of the Year, Best New Artist, and the Rap, Pop Vocal, Rock,
R&B, Alternative and Dance/Electronic album awards. Other Grammy categories are not included.

**Special cases.**
- Milli Vanilli's 1990 Best New Artist award was revoked, so it is not counted as a win.
- Drake withdrew *Certified Lover Boy* from Best Rap Album in 2022. It stays listed as a nomination.
- Song of the Year 1978 was a tie, so both songs count as wins.
- The 2027 ceremony has no nominees in the data yet.

**How people are counted.** Names are matched through Wikidata where possible, so stage names and legal names count as
one person. A band's wins are not passed on to its members. Producer, engineer and songwriter credits exist only for
Album, Record and Song of the Year.

GRAMMY is a trademark of the Recording Academy. This project is not affiliated with or endorsed by the Recording Academy.
""")


PAGES = {
    "Insights": [
        st.Page(overview, title="Who wins", url_path="overview", default=True),
        st.Page(big_four, title="The Big Four", url_path="big-four"),
        st.Page(behind_the_scenes, title="Behind the scenes", url_path="behind-the-scenes"),
        st.Page(never_won, title="Still waiting", url_path="still-waiting"),
        st.Page(compare, title="Compare", url_path="compare"),
        st.Page(patterns, title="What the data says", url_path="patterns"),
    ],
    "Data": [
        st.Page(explore, title="Explore nominations", url_path="explore"),
        st.Page(about, title="About the data", url_path="about"),
    ],
}
pg = st.navigation(PAGES, position="hidden")
ALL_PAGES = [p for pages in PAGES.values() for p in pages]
SHORT = {"Explore nominations": "Explore", "About the data": "About"}


def nav_links():
    for p in ALL_PAGES:
        label = SHORT.get(p.title, p.title)
        if p.url_path == pg.url_path:
            st.markdown(f'<span class="nav-active">{label}</span>', unsafe_allow_html=True)
        else:
            st.page_link(p, label=label)


with st.container(key="topbar"):
    brand, links, menu = st.columns([2, 7, 1], vertical_alignment="center")
    brand.markdown('<div class="brand"><b>Grammy Insights</b><small>68 ceremonies · Data as of Nov 9, 2026</small></div>',
                   unsafe_allow_html=True)
    with links, st.container(key="navlinks", horizontal=True):
        nav_links()
    with menu, st.container(key="navmenu"):
        with st.popover("Menu", use_container_width=True):
            nav_links()

PREV = None
if pg.url_path not in ("about", "patterns", "compare"):
    N, C, era, PREV = apply_filters()
pg.run()

st.markdown(f'<footer class="credit">Data: <a href="{DATA_URL}">Grammy Awards dataset by kaitoland on Kaggle</a>, '
            f'from Wikipedia and Wikidata. <a href="{LICENSE_URL}">CC BY-SA 4.0</a>. '
            "Not affiliated with the Recording Academy.</footer>", unsafe_allow_html=True)
