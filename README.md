# Who Wins the Grammys?

An interactive dashboard of 68 Grammy ceremonies (1959–2026) across the ten biggest categories: Album, Record and Song of the Year, Best New Artist, and six genre album awards.

**Live dashboard:** _link coming soon_

## What it shows

Each page answers one question, with the answer written at the top.

- **Who wins:** the biggest winners across every role, and how the field has grown
- **The Big Four:** top performers, same-night sweeps, and every winner by year
- **Behind the scenes:** the producers, engineers, mastering engineers and songwriters behind the nominees
- **Still waiting:** the most-nominated names without a win, and the longest waits for a first win
- **Explore nominations:** a searchable table of every nomination
- **About the data:** sources, license, and how special cases are counted

The year filter and the extra filters apply to every page. Filters are saved in the link, so a filtered view can be shared, and the filtered data can be downloaded as a CSV.

One finding: the most-nominated person in these categories isn't a performer. It's mix engineer Serban Ghenea, with 43 nominations.

## Built with

Python, pandas, Plotly, Streamlit

## Run it locally

```
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## How the data is handled

- Milli Vanilli's revoked 1990 Best New Artist award is not counted as a win.
- Drake's withdrawn 2022 Best Rap Album nomination stays listed as a nomination.
- The 1978 Song of the Year tie counts both songs as wins.
- People are matched through Wikidata IDs, so stage names and legal names count as one person. A band's wins are not passed on to its members.
- Production, engineering and songwriting credits exist only for Album, Record and Song of the Year.

## Data and license

Data: [Grammy Awards: Nominations, Winners & Credits](https://www.kaggle.com/datasets/kaitoland/grammy-awards-nominations-winners-and-credits) by kaitoland (2026), built from English Wikipedia (CC BY-SA 4.0) and Wikidata (CC0). See `data/SOURCES.md` and `data/EXCLUSIONS.md`.

The data in the `data` folder is shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

GRAMMY is a trademark of the Recording Academy. This project is not affiliated with or endorsed by the Recording Academy.
