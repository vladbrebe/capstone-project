"""Proof of access to IMDb and TMDB. Needs TMDB_TOKEN in .env."""

import datetime as dt
import gzip
import os

import requests
from dotenv import load_dotenv

load_dotenv()
if not os.getenv("TMDB_TOKEN"):
    raise Exception("TMDB_TOKEN is missing. Add it to .env (see .env.example).")

def show_first_lines(url):
    """Print the first 3 lines of a gzipped file
        with `Stream=True` so it doesn't download it all."""
    with requests.get(url, stream=True, timeout=30) as response:
        response.raise_for_status()
        with gzip.open(response.raw, "rt", encoding="utf-8") as file:
            for _ in range(3):
                print(file.readline().strip())


def tmdb(path):
    """Call the TMDB API and return the JSON."""
    response = requests.get(
        "https://api.themoviedb.org/3" + path,
        headers={"Authorization": f"Bearer {os.getenv('TMDB_TOKEN')}"},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


# Use yesterday's date in case the exports are not published yet for today
yesterday = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1)

print("\n ========= IMDb daily rating access =========")
show_first_lines("https://datasets.imdbws.com/title.ratings.tsv.gz")

print("\n ========= TMDB daily ID Export access =========")
show_first_lines(f"https://files.tmdb.org/p/exports/movie_ids_{yesterday:%m_%d_%Y}.json.gz")

print("\n ========= TMDB API access =========")
# ID: tt0111161 Corresponds to the IMDb movie "The Shawkshank Redemption".
# We check that the TMDB agrees with this
imdb_id = "tt0111161"
print(f"Attempting to connect to TMDB, with \"The Shawshank Redemption: {imdb_id}\" ......")

film = tmdb(f"/find/{imdb_id}?external_source=imdb_id")
print("Connection successful.") # I'm in 
film_details = film['movie_results'][0]

tmdb_id = film_details['id']
tmdb_title = film_details['title']
print(f"Title: {tmdb_title}, IMDb ID: {imdb_id}, TMDB ID: {tmdb_id}")

providers = tmdb(f"/movie/{tmdb_id}/watch/providers")
gb = providers["results"].get("GB", {})
print("The keys that come back for GB block:", ", ".join(gb))
gb_streaming = providers["results"].get("GB", {}).get('flatrate', []) # Streaming = 'flatrate'
gb_streaming_string = ''
for item in gb_streaming:
    gb_streaming_string += ', ' + item['provider_name']
print(f"Available to stream in the UK on:{gb_streaming_string[1:]}")
