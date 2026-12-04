from pathlib import Path
from urllib.parse import quote

import streamlit as st

import charts
from data import (CREW_ROLES, GENERAL, PERFORMER_ROLES, ROLE_LABELS, credits_per_album,
                  general_sweeps, load, people_table)

FEEDBACK_EMAIL = ""
DATA_URL = "https://www.kaggle.com/datasets/kaitoland/grammy-awards-nominations-winners-and-credits"
LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"

st.set_page_config(page_title="Grammy Insights", layout="wide")
st.markdown(f"<style>{(Path(__file__).parent / 'styles.css').read_text()}</style>", unsafe_allow_html=True)

noms, credits, ceremonies, categories = load()
YEARS = sorted(noms["year"].unique())
CATS = ["All"] + list(categories["category"])
FIELDS = ["All", "General Field", "Genre album"]
ERAS = ["All time"] + [f"{d}s" for d in range(2020, 1949, -10)]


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


def plot(box, fig):
    box.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def page_head(question, answer):
    st.markdown(f'<div class="question">{question}</div><div class="answer">{answer}</div>', unsafe_allow_html=True)


def toolbar():
    left, right = st.columns([3, 2], vertical_alignment="bottom")
    with left:
        era = st.pills("Decade", ERAS, default=choice_param("era", ERAS), key="era",
                       help="Grouped by the year each ceremony was held. A ceremony honors music from the year before.")
        era = era or "All time"
    with right:
        a, b, c = st.columns(3)
        with a:
            with st.popover("More filters", use_container_width=True):
                category = st.selectbox("Category", CATS, index=CATS.index(choice_param("cat", CATS)))
                field = st.selectbox("Field", FIELDS, index=FIELDS.index(choice_param("field", FIELDS)))
        st.query_params.update({"era": era, "cat": category, "field": field})
        with b:
            with st.popover("Share", use_container_width=True):
                st.caption("This link opens the dashboard with your current filters.")
                st.code(st.context.url + "?" + "&".join(f"{k}={quote(str(v))}" for k, v in st.query_params.items()),
                        language=None)
        return era, category, field, c


era, category, field, dl_slot = toolbar()
N = noms if era == "All time" else noms[noms["year"] // 10 * 10 == int(era[:4])]
if category != "All":
    N = N[N["category"] == category]
if field != "All":
    N = N[N["field_group"] == field]
C = credits[credits["nomination_id"].isin(N["nomination_id"])]
active = [era if era != "All time" else "1959–2026"] + [x for x in (category, field) if x != "All"]
st.markdown('<div class="chips">' + "".join(f"<span>{x}</span>" for x in active) + "</div>", unsafe_allow_html=True)

with dl_slot:
    st.download_button("Download", N.drop(columns=["won", "year", "nominee"]).to_csv(index=False),
                       "grammy_nominations_filtered.csv", "text/csv", key="download", use_container_width=True)


def empty_state(text):
    st.markdown(f'<div class="empty"><b>Nothing to show yet</b><br>{text}</div>', unsafe_allow_html=True)


def overview():
    if N.empty:
        return empty_state("No nominations match these filters. Widen the year range or set Category to All.")
    people = people_table(C).sort_values(["wins", "nominations"], ascending=False)
    leaders = people[people["wins"] == people["wins"].max()]
    most_nom = people.sort_values("nominations", ascending=False).iloc[0]
    per_year = N.groupby("year", as_index=False).agg(n=("nomination_id", "size"), w=("won", "sum"))
    credited = C.groupby("year")["person_key"].nunique()
    lead = " and ".join(leaders["person"].head(2))

    page_head("Who wins the Grammys?",
              f"{lead} lead with {leaders['wins'].iloc[0]} wins each. The most-nominated name is "
              f"{most_nom['person']}, with {most_nom['nominations']} nominations.")

    last, avg = per_year["n"].iloc[-1], per_year["n"].mean()
    kpi_strip([
        ("Nominations", f"{len(N):,}", f"<b>{last}</b> at the latest ceremony, vs <b>{avg:.0f}</b> on average",
         charts.sparkline(per_year["n"])),
        ("Awards given", f"{int(N['won'].sum()):,}", f"Win rate <b>{N['won'].mean():.0%}</b> of nominations",
         charts.sparkline(per_year["w"])),
        ("Most wins", lead, f"<b>{leaders['wins'].iloc[0]}</b> wins each, across every role", ""),
        ("People and acts credited", f"{C['person_key'].nunique():,}",
         f"<b>{credited.iloc[-1]}</b> at the latest ceremony", charts.sparkline(credited)),
    ])

    box = card("per-year", "Nominations per ceremony",
               "The field grows when genre awards are added (1990s) and the Big Four take more nominees (2019 on).")
    plot(box, charts.columns(per_year["year"], per_year["n"], "<b>%{x}</b><br>%{y} nominations", labels=False, height=250))

    a, b = st.columns([1, 1])
    with a:
        box = card("top-all", "Most wins, counting every role",
                   "Dark bars are wins, light bars are all nominations.")
        plot(box, charts.wins_and_noms(people))
    with b:
        period = "year" if era != "All time" else "decade"
        d = N.assign(decade=(N["year"] // 10 * 10).astype(str) + "s")
        pivot = d.pivot_table(index="category_id", columns=period, values="nomination_id", aggfunc="count")
        pivot = pivot.reindex([c for c in categories["category_id"] if c in pivot.index])
        pivot.index = pivot.index.map(categories.set_index("category_id")["category"].str.replace("Best ", ""))
        box = card("heat", f"Nominations by category and {period}", "Darker cells have more nominations. Blank means not awarded that year.")
        plot(box, charts.heatmap(pivot, "<b>%{y}</b>, %{x}<br>%{z} nominations"))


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
        ("Big Four awards", int(gf["won"].sum()), f"From <b>{len(gf):,}</b> nominations", ""),
        ("Same-night sweeps", len(sweeps), "Three or more Big Four wins in one night", ""),
        ("Most Big Four wins", top["person"], f"<b>{top['wins']}</b> of {top['nominations']} nominations", ""),
        ("Nominees per category", f"{size.iloc[-1]:.0f}", f"Up from <b>{size.iloc[0]:.0f}</b> at the first ceremony shown",
         charts.sparkline(size)),
    ])

    a, b = st.columns([3, 2])
    with a:
        box = card("bf-top", "Top performers in the Big Four", "Dark bars are wins, light bars are all nominations.")
        plot(box, charts.wins_and_noms(performers))
    with b:
        box = card("bf-sweeps", "Same-night sweeps", "Number of Big Four awards won in one night.")
        rows = "".join(f'<div class="sweep"><span class="n">{r["awards"]}</span><b>{r["person"]}</b> · {r["year"]}'
                       f'<small>{r["categories"]}</small></div>' for _, r in sweeps.iterrows())
        box.markdown(rows or "No sweeps in these years.", unsafe_allow_html=True)

    box = card("bf-winners", "Every winner", "Pick a category to see its full history.")
    cat = box.segmented_control("Category", sorted(gf["category"].unique()), default=sorted(gf["category"].unique())[0],
                                key="bf-cat", label_visibility="collapsed") or sorted(gf["category"].unique())[0]
    w = gf[(gf["category"] == cat) & gf["won"]].sort_values("year", ascending=False)
    box.dataframe(w[["year", "nominee", "performing_artists"]], hide_index=True, use_container_width=True, height=300,
                  column_config={"year": st.column_config.NumberColumn("Year", format="%d"),
                                 "nominee": "Winner", "performing_artists": "Performed by"})


def behind_the_scenes():
    if C[C["credit_role"].isin(CREW_ROLES)].empty:
        return empty_state("Producer, engineer and songwriter credits exist only for Album, Record and Song of the Year. Pick one of those, or set Category to All.")
    head = st.container()
    role = st.segmented_control("Role", list(ROLE_LABELS), default="engineer/mixer", format_func=ROLE_LABELS.get,
                                key="role", label_visibility="collapsed") or "engineer/mixer"
    table = people_table(C, [role]).sort_values(["wins", "nominations"], ascending=False)
    if table.empty:
        return empty_state("No credits for this role with these filters. Try another role or a wider year range.")
    per = credits_per_album(C)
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
        ("Names per album nominee", int(per["people"].iloc[-1]) if not per.empty else "–",
         f"Median in the {per['decade'].iloc[-1]}, vs <b>{per['people'].iloc[0]:.0f}</b> in the {per['decade'].iloc[0]}"
         if not per.empty else "", charts.sparkline(per["people"]) if not per.empty else ""),
    ])

    a, b = st.columns([3, 2])
    with a:
        box = card("bts-top", f"{ROLE_LABELS[role]} with the most wins", "Dark bars are wins, light bars are all nominations.")
        plot(box, charts.wins_and_noms(table))
    with b:
        box = card("bts-album", "More names on every album",
                   "Median people credited per Album of the Year nominee. Bigger teams and credit rule changes both play a part.")
        if not per.empty:
            plot(box, charts.columns(per["decade"], per["people"].round(0), "<b>%{x}</b><br>Median %{y:.0f} names", height=300))

    with st.expander(f"See all {len(table):,} {ROLE_LABELS[role].lower()}"):
        t = table.assign(rate=table["wins"] / table["nominations"])
        st.dataframe(t[["person", "nominations", "wins", "rate", "first_year", "last_year"]], hide_index=True,
                     use_container_width=True, height=360,
                     column_config={"person": "Name", "nominations": "Nominations", "wins": "Wins",
                                    "rate": st.column_config.ProgressColumn("Win rate", format="percent", min_value=0, max_value=1),
                                    "first_year": st.column_config.NumberColumn("First", format="%d"),
                                    "last_year": st.column_config.NumberColumn("Latest", format="%d")})


def never_won():
    group = st.segmented_control("Show", ["Performers", "Behind the scenes"], default="Performers", key="nw-group") or "Performers"
    table = people_table(C, PERFORMER_ROLES if group == "Performers" else CREW_ROLES)
    if table.empty:
        return empty_state("No names match these filters. Try a wider year range.")
    zero = table[table["wins"] == 0].sort_values(["nominations", "last_year"], ascending=False)
    waited = table.dropna(subset=["first_win"]).copy()
    waited["first_win"] = waited["first_win"].astype(int)
    waited["wait"] = waited["first_win"] - waited["first_year"]
    waited = waited[waited["wait"] > 0].sort_values(["wait", "nominations"], ascending=False)
    first_try = int((table["first_win"] == table["first_year"]).sum())
    if zero.empty or waited.empty:
        return empty_state("Not enough names in this range to compare. Try a wider year range.")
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
    with b:
        box = card("nw-wait", "The longest waits", "Years from a first nomination to a first win.")
        plot(box, charts.hbar(waited[["person", "wait", "first_year", "first_win"]], "person", "wait",
                              "<b>%{y}</b><br>First nominated %{customdata[2]}, first win %{customdata[3]}<br>%{x} years"))


def explore():
    page_head("Explore every nomination", "Search and sort the full list. The filters at the top still apply.")
    q = st.text_input("Search", placeholder="Artist, album, song or person", label_visibility="collapsed")
    view = N.copy()
    if q:
        hit = view["nominee"].str.contains(q, case=False, na=False) | view["performing_artists"].str.contains(q, case=False, na=False)
        people_hit = C[C["person"].str.contains(q, case=False, na=False)]["nomination_id"]
        view = view[hit | view["nomination_id"].isin(people_hit)]
    if view.empty:
        return empty_state(f"No nominations match “{q}”. Check the spelling or clear the search.")
    st.caption(f"{len(view):,} nominations")
    st.dataframe(view.sort_values(["year", "category_id", "nominee_order"], ascending=[False, True, True])[
        ["year", "category", "nominee", "performing_artists", "result"]],
        hide_index=True, use_container_width=True, height=560,
        column_config={"year": st.column_config.NumberColumn("Year", format="%d"), "category": "Category",
                       "nominee": "Nominee", "performing_artists": "Performed by", "result": "Result"})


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
    ],
    "Data": [
        st.Page(explore, title="Explore nominations", url_path="explore"),
        st.Page(about, title="About the data", url_path="about"),
    ],
}
pg = st.navigation(PAGES, position="hidden")

with st.sidebar:
    st.markdown('<div class="brand"><b>Grammy Insights</b><small>68 ceremonies · 10 categories</small></div>',
                unsafe_allow_html=True)
    for section, pages in PAGES.items():
        st.markdown(f'<div class="section">{section}</div>', unsafe_allow_html=True)
        for p in pages:
            st.page_link(p, label=p.title)
    st.markdown('<div class="gap"></div>', unsafe_allow_html=True)
    with st.popover("Send feedback", use_container_width=True):
        who = st.text_input("Your name (optional)")
        msg = st.text_area("What did you notice?")
        body = f"From: {who or 'Anonymous'}\nPage: {pg.title}\nFilters: {', '.join(active)}\n\n{msg}"
        if FEEDBACK_EMAIL:
            st.link_button("Send by email", f"mailto:{FEEDBACK_EMAIL}?subject={quote('Grammy dashboard feedback')}&body={quote(body)}",
                           use_container_width=True)
        else:
            st.caption("Copy this and send it my way:")
            st.code(body, language=None)
    st.markdown(f'<div class="credit">Data: <a href="{DATA_URL}">kaitoland on Kaggle</a>, from Wikipedia and Wikidata. '
                f'<a href="{LICENSE_URL}">CC BY-SA 4.0</a>. Not affiliated with the Recording Academy.</div>',
                unsafe_allow_html=True)

pg.run()
