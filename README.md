# Double Feature 2.0

[Open Double Feature](https://double-feature-sahil.streamlit.app/) to browse, search and rate movies without creating a viewer account.

This Streamlit website uses TMDB for movies released from January 1, 2000 through today. Both the homepage and existing links ending in `?recent=1` open the catalog. The MovieLens research demo and blind study run separately in the academic project.

Install the packages in `requirements.txt`. Set the server secret `TMDB_READ_TOKEN` to your TMDB API Read Access Token. For local use, you can also store it in `work/tmdb-token.txt` in the extracted directory. Launch with `python -m streamlit run outputs/app.py`. Keep credentials out of Git and shared archives.

Search covers all languages and countries, independent of browsing filters. Add a year in parentheses to narrow the results. Open a poster to read the synopsis, choose one to five stars and save a rating. A rating saved from search brings you home. On phones, search stays at the top while you scroll. Swipe through the spotlight and movie rows and use the bottom tabs to switch views.

Tap **More info** or a poster to see the running time, directors, cast and roles where available. **Watch trailer** opens YouTube or Vimeo in another tab. The arrow next to it offers other versions when available. Double Feature prefers official trailers in the original language, then English. The player and regional playback rules belong to the video provider. If the details service is unreachable, you can still rate the movie or try again.

Swipe across **Similar movies** or use the row arrows. Open a suggestion to rate it, or use the back arrow to return to the previous movie. These suggestions come from TMDB recommendations and similar titles, with the same original language first. They exclude rated films, duplicate entries, the current title and releases outside the catalog dates.

Explore includes Indian films, Japanese-language films from Japan and English-language films from the US. Choose Featured for a mix or select a country to browse by year, original language and page. New releases and popularity refresh from TMDB, with a six-hour cache that resets when the date changes.

## How recommendations work

Ratings last for the current browser session. The highest rating of four or five stars takes the first spotlight slot, with ties going to the most recently rated film. **My ratings** lets you edit or remove ratings. Search can still find rated movies. Browse results omit them.

| Your rating | Effect on the list |
| --- | --- |
| 5 or 4 stars | Show more films with shared features. Five stars has the stronger effect. |
| 3 stars | Hide the rated movie and leave other scores alone. |
| 2 or 1 stars | Lower similar picks. One star has the stronger effect. |

**Picked for you** and **Featured** in the unfiltered **For you** view combine the three main collections with similar titles from up to three of your favorites and films by people associated with your likes. Choose a country, language or year to restrict the candidates to that selection. **Most popular** and **Newest first** keep their own ordering.

This version uses a content-based ranking formula. It adds up positive and negative matches for genres, original language, known countries of origin, credited actors, directors and TMDB related films. A dislike only weakly affects language and country. For variety, the first 18 mixed picks get a second ordering pass that reduces repetition of people, primary genres and languages. **Why this pick?** describes a positive match to a specific rating or identifies a general catalog suggestion.

The server uses TMDB IDs to look up at most two actors and two directors per profile. It checks job titles for directors, considers up to 60 eligible credits per role and caches public metadata for six hours. Credits may be incomplete. The ranking weights are hand-tuned. The academic MovieLens results measure a separate model.

## Speed and reliability

The app requests posters and cast portraits as they approach the screen. Movie summaries are sent for the spotlight and open movie. The app reuses details when you rate a film and allows up to two seconds for optional cast and director lookups. Quick ratings without an open detail view allow up to another 2.5 seconds for movie information. These limits cover optional lookups only. Loading the catalog still depends on TMDB and your connection.

When a lookup fails, your rating still counts and the remaining signals guide recommendations. If a single collection fails, you can keep browsing the others and use **Try again**. A missing poster leaves the film title visible. **Search again** lets you edit an unsuccessful search. **Reset filters** returns an empty Explore selection to the defaults for its collection.

Run the offline catalog, movie details, personalization and reliability checks from the project directory with `python -m unittest discover -s tests`. They use sample responses and require no token.

The GitHub repository also preserves the separate MovieLens research scripts and results. For that work, install `requirements-research.txt` in a separate environment. The website uses only `requirements.txt`. MovieLens data credit goes to F. Maxwell Harper and Joseph A. Konstan (2015), [The MovieLens Datasets](https://doi.org/10.1145/2827872).
