"""Save today's UK streaming availability from TMDB. Run it once a day.

Files go in /dags/<username>/output/capstone. The first run also makes
film_ids.csv: the TMDB ID of every non-adult UK film with at least 1,000
IMDb votes. Needs TMDB_TOKEN in .env.
"""

import datetime as dt
import gzip
import json
import os
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter, Retry

from dotenv import load_dotenv
load_dotenv()

IMDB = "https://datasets.imdbws.com"
API = "https://api.themoviedb.org/3"

tmdb = requests.Session()  # reuses one connection, so each call is quicker
tmdb.mount("https://", HTTPAdapter(max_retries=Retry(total=5, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])))
tmdb.headers["Authorization"] = f"Bearer {os.getenv('TMDB_TOKEN')}"
tmdb.get(f"{API}/configuration", timeout=30).raise_for_status()  # stops here if the token is wrong
# The Airflow worker can only write to /dags/<username>/output, not the repo folder
DATA = Path(__file__).resolve().parent.parent / "output" / "capstone"
DATA.mkdir(parents=True, exist_ok=True)


def imdb_rows(name):
    """Stream one of IMDb's gzipped files and yield each row as a list of columns."""
    with requests.get(f"{IMDB}/{name}", stream=True, timeout=60) as response:
        response.raise_for_status()
        with gzip.open(response.raw, "rt", encoding="utf-8") as file:
            next(file)  # skip the header
            for line in file:
                yield line.rstrip("\n").split("\t")


# First run only: find the films in scope, then look up each one's TMDB ID
if not os.path.exists(DATA / "film_ids.csv"):
    voted = {row[0] for row in imdb_rows("title.ratings.tsv.gz") if int(row[2]) >= 1000}
    uk = {row[0] for row in imdb_rows("title.akas.tsv.gz") if row[3] == "GB" and row[0] in voted}
    films = [row[0] for row in imdb_rows("title.basics.tsv.gz")
             if row[1] == "movie" and row[4] == "0" and row[0] in uk]
    lines = ["imdb_id,tmdb_id\n"]
    for imdb_id in films:
        try:
            found = tmdb.get(f"{API}/find/{imdb_id}?external_source=imdb_id", timeout=30).json()
        except requests.RequestException:
            continue
        if found.get("movie_results"):
            lines.append(f"{imdb_id},{found['movie_results'][0]['id']}\n")
    with open(DATA / "film_ids.csv", "w") as file:  # written last, so it only exists once complete
        file.writelines(lines)

# Every run: save each film's UK (GB) offers, one JSON line per film.
# One call at a time stays well under TMDB's limit of about 40 a second.
today = dt.date.today().isoformat()
with open(DATA / "film_ids.csv") as file, gzip.open(DATA / f"availability_{today}.jsonl.gz", "wt") as out:
    next(file)  # skip the header
    for line in file:
        imdb_id, tmdb_id = line.strip().split(",")
        try:
            response = tmdb.get(f"{API}/movie/{tmdb_id}/watch/providers", timeout=30)
            gb = response.json().get("results", {}).get("GB") if response.ok else None
        except requests.RequestException:
            continue  # skip this film today
        out.write(json.dumps({"date": today, "imdb_id": imdb_id, "tmdb_id": int(tmdb_id),
                              "status": response.status_code, "gb": gb}) + "\n")