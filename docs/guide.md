# Double Feature user guide

[Project overview and local setup](../README.md)

[Open Double Feature](https://double-feature-sahil.streamlit.app/) to browse, search and rate movies without creating a viewer account.

Double Feature helps you choose a movie, check where to watch it in India and look back at your favorites. The Streamlit app uses TMDB for films released since 2000. Future cinema and digital dates appear in a separate calendar. The MovieLens research demo and blind study run separately in the academic project.

## Try Double Feature Wrapped

1. Search for a film such as **Jailer (2023)**. Check the language, open the poster, choose your stars and save. Rate several titles to see more of your taste.
2. On **Home** or **My taste**, open **Double Feature Wrapped**. Swipe sideways, tap **Next**, use the progress bar or press the arrow keys. Tap a poster for details. Close the recap to return.
3. On the last page choose **Preview & save card**, then **Save card as PNG**. The 1080 × 1920 image shows your counts and badge without film titles. You decide where to share it.

The recap covers all ratings and watched history available in the current browser profile. A film that appears in both counts once in the opening total. Watchlist entries alone do not count. The favorite posters show up to five films with four or five stars, with the newest rating first in a tie. Genre counts can overlap. The language count uses one original language per film.

The personality badge is a playful summary. Favorites across three or more languages earn Global Explorer. Otherwise the most common favorite genre guides the badge. Hidden favorites need a recorded count of 1–500 TMDB votes. Older records without counts cannot qualify. Next up reranks a small pool from Home and excludes ratings, the watchlist and watched history. A missing match leaves an invitation to explore.

New and edited ratings store the time of the latest save in this browser. Earlier ratings keep their original order and have no invented timestamp. A release date never stands in for a viewing date. Clearing browser data removes the history used for Wrapped. The app creates the card only when requested and never sends it to friends automatically.

## Run locally

Install the packages in `requirements.txt`. Set the server secret `TMDB_READ_TOKEN` to your TMDB API Read Access Token. For local use, you can also store it in `work/tmdb-token.txt` in the extracted directory. Launch with `python -m streamlit run outputs/app.py`. Keep credentials out of Git and shared archives.

Search covers all languages and countries, independent of browsing filters. Add a year in parentheses to narrow the results. Open a poster to read the synopsis, choose one to five stars and save a rating. A rating saved from search brings you home. On phones, use the tabs below search to switch views. Swipe through the spotlight and movie rows to see more titles.

Tap **More info** or a poster to see the running time, directors, cast and roles where available. **Watch trailer** opens YouTube or Vimeo in another tab. The arrow next to it offers other versions when available. Double Feature prefers official trailers in the original language, then English. The player and regional playback rules belong to the video provider. If the details service is unreachable, you can still rate the movie or try again.

Swipe across **Similar movies** or use the row arrows. Open a suggestion to rate it, or use the back arrow to return to the previous movie. These suggestions come from TMDB recommendations and similar titles, with the same original language first. They exclude rated films, duplicate entries, the current title and releases outside the catalog dates.

Explore includes Indian films, Japanese-language films from Japan and English-language films from the US. Choose Featured for a mix or select a country to browse by year, original language and page. New releases and popularity refresh from TMDB, with a six-hour cache that resets when the date changes.

## Upcoming movies and release calendar

Choose **Explore → Upcoming movies** or tap **Upcoming** on Home. India is selected first. **Next 30 days** covers tomorrow through day 30 in the selected country. Choose India, Japan or the United States, then filter by original language and cinema or digital release. The US uses Eastern time to decide when a new day starts.

Open **Release calendar** to browse the rest of this month including today and the next six months. Choose a highlighted day to see its films. **All dates** shows the whole month again. The small numbers count loaded events. **Load more releases** checks more titles and can fill earlier dates too. Each batch covers up to 40 titles in TMDB popularity order. Confirmed dates are shown in chronological order.

Open a film for details or choose **Add to calendar** and then **Download calendar file (.ics)** to save one all-day event. Import it with a compatible calendar app. The file contains the title, release type, country, date and a TMDB movie link. It has no personal data, alarms or automatic updates. Check back before making plans.

The app checks [regional TMDB release records](https://developer.themoviedb.org/reference/movie-release-dates) for limited cinema, cinema and digital dates. It combines same-day cinema openings but keeps a separate digital release. Digital may mean rental or purchase. For Indian subscription availability, use **My OTT platforms**. Schedules can change, dates can be missing and the service caches responses for up to an hour. Reopen Upcoming movies to request the latest available schedule. A failed lookup can be retried without losing earlier results. Calendar listings stay separate from search, ratings, watched history and recommendations.

## My OTT platforms in India

On **Explore**, tap **My OTT platforms** or use the **My platforms** shortcut on Home. Pick one or more of the 16 listed services and tap **Show movies**. Any selected service can qualify a film. Each card shows the matching platforms. Open the poster for **Where to Watch** and check the listing before playing. Availability, subscription tiers and audio tracks can change. Double Feature never asks for your streaming passwords or checks your actual plan.

Choose **Discover** for films you haven’t rated or marked watched. Filter by original language, genre and release year, then sort the current catalog by **For you**, **Most popular** or **Newest first**. Choose **My watchlist** to check movies you saved, including rated titles. You can also open **My lists → Watchlist → Check my platforms**. Other views, searches and shared links keep their usual scope.

The browser stores only the confirmed provider IDs under `double-feature:platforms:v1`. Anyone using the same browser profile can see these choices. Blocked or full storage falls back to the current tab. **Reset filters** keeps your platforms. **Change platforms → Forget platforms** removes the saved selection without touching ratings, watchlist or watched history.

Availability data comes from JustWatch via TMDB. The app uses [TMDB Discover](https://developer.themoviedb.org/reference/discover-movie) with the India watch region, selected provider IDs and subscription filter, then verifies each movie using [its India provider listings](https://developer.themoviedb.org/reference/movie-watch-providers). Only a matching subscription provider ID qualifies. Rentals, purchases, free offers and separate add-on channels cannot qualify a title. Catalog results and watchlists are checked in pages of up to 20 candidates, so a page can be short or empty. Use **Next** when available. Slow or unavailable listings are omitted with a retry option. Listings are cached for up to six hours.

## Movie Taste Match

On **Home** or **My taste**, choose **Invite a friend**. Pick one to five genres and optionally up to three original languages. **Use my favorites** suggests the most frequent choices from four- and five-star ratings in this browser. Edit the choices before selecting **Create invite**. Review the link, then copy it, open a WhatsApp draft, or choose **Play on one phone**.

Your friend opens the invitation, picks their preferences and selects **Compare tastes**. **Surprise us** opens a random pick, avoiding the previous one when possible. Your friend can send the result back with **Share result**. There is no automatic reply or live room.

The versioned `?match=` link contains one set of genre IDs and language codes for an invitation, or both sets for a result. Anyone with the URL can see or forward those choices. The URL can appear in history and hosting logs. It contains no account identifier, rated titles, stars, watched history or watchlist. WhatsApp result drafts also include the score and up to three recommended titles. The app adds no new persistent profile, database, paid service or sign-in.

For each category, the overlap percentage equals 200 times the number of shared choices divided by both players’ combined number of selections. Genres contribute 75% and languages 25% when both players select languages. Otherwise only genres count. The score describes the choices, with no claim about predicted enjoyment.

Both players have equal weight in the ranking. Up to eight cached catalog searches look for matching genres and crossovers across the selected languages, defaulting to India, Japan and the US when neither player selects a language. The app shows up to six films with match explanations, giving priority to films that suit both players. The score stays the same when the result is reopened. Picks can change with the live catalog. Personal ratings and viewed films do not change the shared ranking, so it can include familiar titles.

## My taste

Open **My taste** in the navigation bar or from **My ratings** or **My lists**. The dashboard shows how many movies you rated, your average score out of five, how many you rated four or five stars and how many you marked as watched. Saving a film to your watchlist or rating it alone does not mark it as watched.

Switch the charts between **Favorites**, **All rated** and **Watched**. Each film counts once per genre, so the genre counts can add up to more than the number of films. Each title has one original language and one release decade. Select a chart item to see its films, filter by stars or open a poster to change a rating. Unrated watched films are excluded from the average.

**More like** opens AI Movie Finder using a top favorite's title, year and original language when supported. The dashboard reuses the ratings and history saved in this browser profile. Anyone sharing this profile can see them. The dashboard adds no account, tracking service or separate stored copy. Clearing site data removes the saved library.

## Where to Watch in India

Open a movie's details and look below Watchlist and Mark watched. In Group Movie Night, expand **Where to Watch** under any shortlisted film. The winner shows its options automatically. The market is India for every movie, regardless of original language or country of production.

Listings come from [JustWatch](https://www.justwatch.com/in) via [TMDB Watch Providers](https://developer.themoviedb.org/reference/movie-watch-providers). The app labels free, ad-supported, subscription, rental and purchase options separately. A service can appear more than once if it offers different access methods. Double Feature remains free. Providers may charge for viewing. Availability, plans and audio languages can change. Confirm them with the provider before paying.

**Search JustWatch** opens an India title search. Check the language and year when two films have the same name. **Check on TMDB** opens an India watch page for that movie ID. Neither link starts playback. Missing Indian listings appear separately from service failures.

Movie details request providers alongside credits and trailers. Group shortlists fetch only the selected films in parallel with a 2.5-second wait limit. Successful movie responses are cached for up to six hours. This uses the existing TMDB token and requires no new service or viewer account.

## Group Movie Night

On Home, tap **Start movie night** below the spotlight. Choose 2–8 players and pass one phone around. Each player can choose a language, genre and mood or leave any of them open. These are preferences. A movie can match some of them and still make the shortlist.

The app fetches public TMDB titles for the requested languages or uses the three home markets when no language is selected. It balances average fit with a bonus for players whose choices earlier picks missed. Fit is the mean of each player's fraction of matching choices. A player who leaves everything open has no effect on the percentage. Expect five films, or up to eight for larger groups, when enough titles are available.

Swipe right to like or left to dislike. Buttons also let you like, skip, dislike and undo. Lock each ballot before passing the phone. Most likes wins, with fewer dislikes as the first tie-breaker. **Surprise Me** can draw once from tied leaders. A round without likes has no winner. **New lineup** omits up to 40 recent picks. **Share winner** and **Share shortlist** open WhatsApp drafts with movie links. You decide who receives a message and whether to send it.

Preferences go to the current Streamlit session for retrieval. The browser counts votes in memory and discards each individual ballot after locking. Results show group totals, which can reveal votes in small groups. Reloading or exiting ends the game. This mode does not use personal ratings or change watchlists. The shared link opens the site, not a remote voting room.

## AI Movie Finder

On Home, scroll below the spotlight. Describe the movie you want in English and tap **Find movies**, or start with an example. Edit your request and submit it again to refine the results. The search field at the top still finds titles. Its results also offer a shortcut to the finder.

- Try “A Tamil action movie like Jailer with comedy and a powerful hero”.
- Try “Japanese animation with beautiful scenery and an emotional ending”.
- Try “An English sci-fi thriller in space under 2 hours, no horror”.

The finder shows the filters it recognized. It supports one original language, combinations of genres, excluded genres, selected countries of origin, years and upper runtime limits. For a comparison film, use **like** or **similar to**. Put longer titles and years in quotes, as in **like "Jailer (2023)"**. The named film, watched titles and rated films are excluded. Runtime limits use individual film details, skipping unknown lengths. Under two hours allows at most 119 minutes.

The app retrieves up to three pages of TMDB candidates, plus related movies or an extra keyword page where relevant. It applies the recognized filters before ranking. The [MiniLM sentence encoder](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) compares the request with movie titles, genres and summaries. Text overlap, the comparison film, votes and your existing ratings also influence the ranking. The top 12 are eligible for display. Story details, moods and ending preferences are estimates. Check content and age ratings separately.

The first request downloads the pinned tokenizer and a roughly 23 MB quantized ONNX model from Hugging Face. The app verifies both files and runs the model on the server CPU. No AI key, external inference service or GPU is needed. The initial download may take a few seconds. If the model is unavailable, the results label switches to **Keyword matching** and offers a retry. Other parts of the site do not require the model download.

The app keeps the finder request in the current session. The encoder caches only public film descriptions and their vectors. TMDB receives catalog filters, recognized topic keywords and any comparison title needed for lookup. Hugging Face serves static model files. Finder requests are not saved to the browser’s ratings or lists.

## Trending Movies, Hidden Gems and New Releases

On **Home**, tap a shortcut below the moods or choose **View all** beside a row. You can also pick a collection in **Explore**. Use **Original language** to narrow your choices. Bookmark any poster to save it for later. Movies you have rated or marked watched stay out of all three collections.

- **Trending Movies** follows the first two pages of [TMDB’s weekly movie chart](https://developer.themoviedb.org/reference/trending-movies). The chart is worldwide. Numbers keep the original positions after date, language and viewing-history filters. The language menu lists available chart languages.
- **Hidden Gems** highlights films at least one year old with a TMDB score of 7/10 or higher, 50–500 votes and a story genre. We use the vote count as an estimate of how widely known a film is. Your ratings help order matching films.
- **New Releases** shows popular films with an original release date in the last 90 days, including today. The newest appear first. Dates refer to initial release and may differ from local cinema or streaming dates.

For Hidden Gems and New Releases, the default selection combines up to 20 candidates each from India, Japan and Hollywood. Choosing one language loads up to 20 matches across countries using [TMDB Discover](https://developer.themoviedb.org/reference/discover-movie). Home previews show up to 12 titles apiece and skip movies already on a Home row. The expanded collection can therefore include titles from other rows.

Public discovery results are cached for three hours, with a new date boundary each day. The app loads the feeds concurrently and keeps successful rows usable during partial outages. Personal rankings and exclusions are applied separately for each session. The feature uses the same TMDB token and adds no paid service.

## Pick a mood or get a surprise

On **Home**, look below the spotlight for **What’s your mood?**. Choose one of nine moods, an original language, a maximum running time or any combination. Tap the same mood again to clear it. **Reset** restores the full homepage. These choices and recent surprises last for the current session. Your saved ratings stay separate.

**Surprise me** opens an unrated film from the current recommendations. You can try it without choosing a mood or rating anything first. **Pick another** cycles through the available matches before repeating a title. You can rate the result in the same window. If no films match, change a filter or tap **Reset**.

Moods use [TMDB genre tags](https://developer.themoviedb.org/reference/discover-movie) as a guide. For example, **Make me laugh** includes comedies and excludes horror. Check age ratings separately for family viewing. **Any language** mixes the three featured markets. A specific language searches across countries. The filtered list uses your existing preferences to rank matches and excludes movies you already rated. Similar movies in the details window are a separate way to explore.

The picker shows up to 18 candidates. With a time limit of 90, 120 or 150 minutes, it checks individual running times for up to 12 top candidates. Movies that exceed the limit or lack a verified runtime are skipped. Surprise picks give higher-ranked films more weight. The app uses the existing free catalog integration and requires no new account, database or paid service.

## My lists

Tap the bookmark in the top right corner of a poster to save it for later. You can also open a movie and tap **Watchlist**. The gold bookmark removes it. The newest 18 saved films appear on Home under **My watchlist**. **My lists** opens the full watchlist and watched history, newest first.

Choose **Mark watched** from the watchlist or an open movie, including a surprise. This moves the movie into **Watched** and records the date you marked it. Open it there and tap **Mark unwatched** to remove it from history. You can then bookmark it again. Each movie has one entry, identified by its TMDB ID.

Watched movies stay out of fresh recommendations, Explore, mood results, similar titles and surprises. They remain searchable. Ratings and history are independent. Marking a movie watched never assigns stars, and saving or clearing a rating leaves your lists intact. You may still see a favorite in your personal spotlight or ratings row.

## Saved ratings and browser storage

Choose your stars and tap **Save rating**. Reopen the same link in the same browser profile on the same device to see your ratings and personalized picks. If you use WhatsApp, open the link in your usual browser each time. Private browsing, clearing site data or browser cleanup can erase your history. Anyone using the same browser profile can see or change it.

Under **My ratings**, select a movie to edit or remove its rating. **Clear all ratings** asks for confirmation before resetting the list in this browser. Changes sync across open tabs. If storage is full or blocked, a warning appears and new changes may last only in the current tab.

Double Feature keeps ratings in the original `double-feature:ratings:v1` browser entry. A separate `double-feature:lists:v1` entry contains the watchlist and history with movie details, status and when each entry was added. Both restore in the same browser profile on the same device. There is no cross-device sync. Clearing site data can remove both entries.

Opening the site sends the entries to the current Streamlit session for ranking and display. There is no viewer account or permanent server database. The server validates the entries, keeps viewer information out of shared caches and fetches public film information from TMDB. Each entry supports up to 2,000 movies or 2 million characters, subject to browser storage limits.

## How recommendations work

The highest rating of four or five stars takes the first spotlight slot, with ties going to the most recently rated film. Search can still find rated movies. Browse results omit them. On return, all valid ratings contribute to exclusions and the taste profile. To keep startup responsive, cast and related-film details refresh for up to three favorites and one dislike. The exact recommendations may change between visits.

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

Run `python -m unittest discover -s tests` from the project directory for the Python suite. Run `node --test tests/ratings.test.cjs tests/night.test.cjs tests/watch.test.cjs tests/taste.test.cjs tests/match.test.cjs tests/streaming.test.cjs tests/releases.test.cjs tests/wrapped.test.cjs` for the JavaScript suite. Both run without a token. The hosted app only needs the Python dependencies.

## What the research measured

The separate MovieLens 1M experiment compared collaborative filtering, popularity, genre similarity, a score blend and LightGBM using a chronological split. A hit meant finding at least one later four- or five-star favorite in the first ten recommendations. The frozen LightGBM ranker reached 528 of 807 returning viewers and 46 of 101 viewers starting with five ratings. Collaborative filtering had the highest NDCG@10 for returning viewers. Popularity led on that measure for the five-rating group. Those results describe the offline study. The live TMDB catalog uses the content-based method described above.

The GitHub repository also preserves the separate MovieLens research scripts and results. For that work, install `requirements-research.txt` in a separate environment. The website uses only `requirements.txt`. MovieLens data credit goes to F. Maxwell Harper and Joseph A. Konstan (2015), [The MovieLens Datasets](https://doi.org/10.1145/2827872).
