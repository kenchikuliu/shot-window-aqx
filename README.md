# Shot Window

Shot Window is a browser prototype for the AQX Sports Analytics Data Bowl 5.0. It compares non-penalty shot volume and chance quality when teams are leading, level, or trailing in the 2022 men's World Cup knockout stage. A coach or analyst can use the filters to identify which score states and pitch zones merit video review.

## Run

Open `index.html` in a browser. The prototype works offline and requires no keys or frontend packages. It filters by team, half, and score state and exports the displayed zone counts as CSV.

## Data and method

Data and existing expected-goals estimates come from [StatsBomb Open Data](https://github.com/statsbomb/open-data). Source events stay outside the repository. `data.js` contains aggregate counts, xG sums, and exposure time only. The logo comes from the [official logo repository](https://github.com/hudl/logos).

Run `python build_data.py` with internet access to rebuild the aggregates. The builder checks the score reconstruction against each official fixture and matches zone totals to shot counts. `data-audit.json` records source hashes and aggregate counts.

The analysis covers periods one and two in all 16 knockout matches, including stoppage time. Match state is evaluated immediately before the shot. Penalties affect the match score but are excluded from shot metrics. Extra time and shootouts are excluded from the dashboard. Shots per 90 use time spent in the selected score state, pooled in team-minutes for the all-team view. xG per shot uses StatsBomb estimates and is undefined for empty selections. The analysis is descriptive, and small samples or different opposition can drive differences.

Built for the competition with Codex assistance. The prototype does not train an xG model or predict match outcomes.
