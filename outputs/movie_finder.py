"""Structured movie constraints plus semantic retrieval over public film descriptions."""
from concurrent.futures import wait
from dataclasses import dataclass
from datetime import date, timedelta
from math import log1p, tanh
import re

import requests
import streamlit as st

if __package__:
    from . import meaning, recent_movies as tm
else:
    import meaning
    import recent_movies as tm


EXAMPLES = {
    "Like Jailer": "A Tamil action movie like Jailer with comedy and a powerful hero",
    "Emotional anime": "Japanese animation with beautiful scenery and an emotional ending",
    "Space thriller": "An English sci-fi thriller in space under 2 hours, no horror",
}
GENRE_WORDS = {
    28: r"action", 12: r"adventures?|adventurous", 16: r"anime|animated|animation|cartoons?",
    35: r"comedy|comedies|comic|funny|hilarious|make me laugh",
    80: r"crime", 99: r"documentar(?:y|ies)", 18: r"dramas?|dramatic",
    10751: r"family(?:[ -]friendly)?|for (?:the )?(?:kids|children)",
    14: r"fantasy", 27: r"horror|scary|scares|frightening",
    10402: r"musicals?", 9648: r"myster(?:y|ies)", 10749: r"romance|romantic|love stor(?:y|ies)",
    878: r"sci[ -]?fi|science[ -]fiction", 53: r"thrillers?|suspense(?:ful)?",
    10752: r"war (?:films?|movies?)", 37: r"westerns?",
}
GENRE_RE = re.compile(r"\b(?:" + "|".join(f"(?P<g{k}>{v})" for k, v in GENRE_WORDS.items()) + r")\b")
COUNTRIES = {"indian": "IN", "india": "IN", "hollywood": "US", "american": "US",
             "usa": "US", "japan": "JP", "south korea": "KR", "british": "GB"}
LANG = {name.lower(): code for code, name in tm.LANGUAGES.items() if code}
LANG.update({"bollywood": "hi", "kollywood": "ta", "mandarin": "zh"})
TOPICS = ("time travel", "space travel", "outer space", "heist", "revenge", "prison escape",
          "friendship", "alien invasion", "serial killer", "survival", "robot", "superhero",
          "artificial intelligence", "dystopia", "road trip", "amnesia", "time loop")
STOP = set("a an and any about are be best but can comedy come do english film films find for from give good "
           "after before between since through until released "
           "i in is it like looking me movie movies of on or please recommend recommendations see show "
           "some something suggest that the to want watch with would you".split())
DURATION = (r"(?P<number>\d{1,3}(?:\.\d+)?)\s*-?\s*(?P<unit>hours?|hrs?|h|minutes?|mins?|m)\b"
            r"(?:\s*(?:and )?(?P<extra>\d{1,2})\s*(?:minutes?|mins?|m)\b)?")
LIMIT_BEFORE = re.compile(r"\b(?P<cap>under|less than|shorter than|below|up to|within|at most|"
                          r"no (?:longer|more) than|max(?:imum)?)\s+" + DURATION)
LIMIT_AFTER = re.compile(r"(?<![\w.])" + DURATION + r"(?P<description>(?:\s+[a-z]+){0,3}?)"
                         r"\s+(?:or (?:less|shorter)|max(?:imum)?)\b")


class Guidance(ValueError):
    """A viewer can correct the request without changing the catalog."""


@dataclass(frozen=True)
class Plan:
    language: str
    country: str
    include: tuple
    exclude: tuple
    any_genre: bool
    start: date
    end: date
    minutes: int
    title: str
    phrase: str
    topic: str


def reference(text):
    # A preference can introduce another comparison, e.g. "I like comedies like Jailer".
    preference = re.match(r"^(?:i|we)\s+(?:(?:really|usually|generally|mostly)\s+)?like\s+", text, re.I)
    if preference:
        rest = text[preference.end():]
        hint = rest.casefold()
        if not rest.startswith(('"', '“')) and (
            GENRE_RE.search(hint) or re.search(r"\b(?:movies?|films?|rom[ -]?coms?|like|similar to)\b", hint)
            or any(re.search(r"\b" + re.escape(word) + r"\b", hint) for word in (*LANG, *COUNTRIES))
        ):
            text = rest
    match = re.search(r"(?<!would )(?<!'d )(?<!’d )(?<!feel )\b(?:like|similar to|in the style of)\s+", text, re.I)
    if not match:
        return "", text
    tail = text[match.end():]
    quoted = re.match(r'["“]([^"”]+)["”]', tail)
    if quoted:
        title, end = quoted[1], quoted.end()
    else:
        languages = "|".join(map(re.escape, LANG))
        countries = "|".join(map(re.escape, COUNTRIES))
        title = re.split(r"[,;!?]|\s+(?:with(?:out)?|but|except|under|less than|after|before|since|about|"
                         rf"that|and (?=a |an |some |no |without |under )|in (?:{languages})|"
                         rf"from (?:{countries}|(?:19|20)\d\d))\b", tail, maxsplit=1, flags=re.I)[0]
        end = len(title)
    title = title.strip(" .\"'“”")
    if not title or len(title) > 85 or len(title.split()) > 12:
        raise Guidance('Put one movie title in quotes after “like”, for example like "Jailer (2023)".')
    return title, text[:match.start()] + " " + tail[end:]


def parse(prompt, today):
    title, text = reference(" ".join(prompt[:300].split()))
    text = re.sub(r"\brom[ -]?coms?\b", "romantic comedy", text.casefold())
    text = re.sub(r"(\d)h(?=\d)", r"\1h ", text)
    text = re.sub(r"\b(one|two|three)[ -]+(?=hours?|hrs?)",
                  lambda m: {"one": "1 ", "two": "2 ", "three": "3 "}[m[1]], text)
    def detect(mapping):
        return {code for name, code in mapping.items() if re.search(r"\b" + re.escape(name) + r"\b", text)}

    languages, countries = detect(LANG), detect(COUNTRIES)
    if len(languages) > 1 or len(countries) > 1:
        raise Guidance("Choose one original language and one country at a time.")
    language, country = next(iter(languages), ""), next(iter(countries), "")
    inc, exc = [], []
    previous, negative, either = 0, False, False
    for tag in GENRE_RE.finditer(text):
        gap = text[previous:tag.start()]
        negated = re.search(r"\b(no|not|without|avoid|exclude|excluding|nothing|non|don't want|don’t want)"
                            r"[\s-]+(?:(?:any|too|a|the|very|much|too much)\s+)?$", gap)
        negative = bool(negated or (negative and re.fullmatch(r"[\s,]*(?:or|and)?[\s,]*", gap)))
        either |= bool(inc and not negative and re.fullmatch(r"\s+or\s+", gap))
        (exc if negative else inc).append(int(tag.lastgroup[1:]))
        previous = tag.end()
    if set(inc) & set(exc):
        raise Guidance("The same genre is requested and excluded. Choose one and try again.")
    if re.search(r"\b(?:no|without|avoid)\s+(?:violence|gore|nudity|sex|swearing|profanity)\b", text):
        raise Guidance("I can exclude genres, but can’t verify individual scenes. Check content ratings before watching.")

    start, end = date(tm.FIRST_YEAR, 1, 1), today
    years = re.findall(r"\b(?:(after|since|from|before|until|through)\s+)?((?:19|20)\d\d)\b", text)
    if len(years) > 2:
        raise Guidance("Use one release year or a range of two years.")
    if years:
        # Explicit bounds can appear in either order. Bare dates form an inclusive range.
        for i, (operator, value) in enumerate(years):
            year = int(value)
            if operator in ("after", "since", "from") or (not operator and i == 0):
                start = max(start, date(year + int(operator == "after"), 1, 1))
            if operator in ("before", "until", "through") or (not operator and i == len(years) - 1):
                end = min(end, date(year - int(operator == "before"), 12, 31))
    elif decade := re.search(r"\b((?:19|20)\d0)s\b", text):
        first = int(decade[1])
        start, end = max(start, date(first, 1, 1)), min(today, date(first + 9, 12, 31))
    elif re.search(r"\b(latest|recent|new releases?)\b", text):
        start = today - timedelta(days=89)
    if start > end:
        raise Guidance(f"Choose a release year between {tm.FIRST_YEAR} and {today.year}.")
    limit = LIMIT_BEFORE.search(text) or LIMIT_AFTER.search(text)
    minutes = 0
    if limit:
        parts = limit.groupdict()
        minutes = round(float(parts["number"]) * (60 if parts["unit"].startswith("h") else 1))
        minutes += int(parts["extra"] or 0)
        minutes -= int(parts.get("cap") in ("under", "less than", "shorter than", "below"))
        if not 1 <= minutes <= 600:
            raise Guidance("Use a length such as “under 2 hours” or “up to 90 minutes”.")
        text = text[:limit.start()] + parts.get("description", "") + " " + text[limit.end():]
    # Avoid embedding a negated genre as positive evidence.
    for genre in exc:
        text = re.sub(r"\b(?:" + GENRE_WORDS[genre] + r")\b", " ", text)
    phrase = " ".join(text.split()).strip(" ,.?!")
    topic = next((t for t in TOPICS if re.search(r"\b" + t + r"s?\b", phrase)), "")
    if not (title or inc or exc or language or country or years or minutes or
            set(re.findall(r"[a-z]{3,}", phrase)) - STOP):
        raise Guidance("Try a genre, a story idea or a movie you liked. Describe it in English.")
    return Plan(language, country, tuple(dict.fromkeys(inc)), tuple(dict.fromkeys(exc)),
                either, start, end, minutes, title, phrase, topic)


def title_key(value):
    return " ".join(re.findall(r"\w+", value.casefold()))


def lookup(plan, today, token):
    if not plan.title:
        return None
    results, _ = tm.search_movies(plan.title, today, 1, token)
    name = title_key(re.sub(r"\s+\(?\d{4}\)?$", "", plan.title))
    exact = [m for m in results.values() if name in
             (title_key(m["title"]), title_key(str(m.get("original_title") or "")))]
    if not exact:
        raise Guidance(f'Couldn’t identify “{plan.title}”. Check the title or add a release year in parentheses.')
    return max(exact, key=lambda m: (m["original_language"] == plan.language, m["vote_count"]))


def matches(movie, plan):
    tags = set(movie["genre_ids"])
    return (plan.start.isoformat() <= movie["release_date"] <= plan.end.isoformat()
            and (not plan.language or movie["original_language"] == plan.language)
            and (not plan.country or plan.country in (movie.get("origin_country") or []))
            and not tags.intersection(plan.exclude)
            and (not plan.include or (bool(tags.intersection(plan.include)) if plan.any_genre
                                     else tags.issuperset(plan.include))))


@st.cache_data(ttl=10800, max_entries=320, show_spinner=False)
def candidates(language, country, genres, excluded, start, end, minutes, page, topic, _token):
    """Only normalized public filters enter the shared cache, never the request or viewer profile."""
    params = {"page": page, "include_video": "false", "primary_release_date.gte": start,
              "primary_release_date.lte": end, "sort_by": "popularity.desc"}
    for key, value in (("with_genres", genres), ("without_genres", excluded),
                       ("with_original_language", language), ("with_origin_country", country)):
        if value:
            params[key] = value
    if minutes:
        params.update({"with_runtime.gte": 1, "with_runtime.lte": minutes})
    if topic:
        terms, _ = tm.fetch_page("search/keyword", {"query": topic}, _token)
        term = next((v["id"] for v in terms if isinstance(v, dict) and v.get("name") == topic
                     and type(v.get("id")) is int), None)
        if not term:
            return []
        params["with_keywords"] = term
    raw, _ = tm.fetch_page("discover/movie", params, _token)
    films = list(tm.filtered(raw, date.fromisoformat(end), language=language).values())
    if country:
        films = [dict(m, origin_country=[country]) for m in films]
    return films


def labels(plan, ref, today):
    result = []
    if ref:
        result.append("Like " + tm.movie_label(ref))
    if plan.language and (not ref or ref["original_language"] != plan.language):
        result.append(tm.LANGUAGES[plan.language])
    if plan.country:
        result.append(tm.LABELS["country"][plan.country])
    if plan.include:
        result.append((" or " if plan.any_genre else " + ").join(tm.GENRES[g] for g in plan.include))
    result.extend("No " + tm.GENRES[g].lower() for g in plan.exclude)
    if plan.start != date(tm.FIRST_YEAR, 1, 1) or plan.end != today:
        if plan.start == today - timedelta(days=89):
            result.append("Last 90 days")
        elif plan.start.year == plan.end.year:
            result.append(str(plan.start.year))
        else:
            result.append(f"{plan.start.year}–{plan.end.year}")
    if plan.minutes:
        result.append(f"Up to {plan.minutes} min")
    return result


def collect(plan, ref, today, token, pool):
    genres = ("|" if plan.any_genre else ",").join(map(str, plan.include))
    if not genres and ref:
        genres = "|".join(map(str, ref["genre_ids"][:3]))
    excluded = ",".join(map(str, plan.exclude))
    params = (plan.language, plan.country, genres, excluded, str(plan.start), str(plan.end), plan.minutes)
    tasks = [(pool.submit(candidates, *params, n, "", token), "catalog") for n in (1, 2, 3)]
    if plan.topic:
        tasks.append((pool.submit(candidates, *params, 1, plan.topic, token), "topic"))
    if ref:
        tasks.append((pool.submit(tm.film_details, ref["id"], ref["original_language"], today, token), "related"))
    ready, pending = wait([job for job, _ in tasks], timeout=7)
    for job in pending:
        job.cancel()
    entries, related, topical = {}, set(), set()
    failed = bool(pending)
    for job, kind in tasks:
        if job not in ready:
            continue
        try:
            response = job.result()
        except requests.RequestException:
            failed = True
            continue
        films = response["related"] if kind == "related" else response
        for movie in films:
            mid = movie["id"]
            if kind == "related":
                related.add(mid)
            if kind == "topic":
                topical.add(mid)
            if matches(movie, plan):
                entries.setdefault(mid, movie)
    if failed and not entries:
        raise requests.RequestException("Movie sources unavailable")
    return entries, related, topical, failed


def description(movie):
    genres = ", ".join(tm.GENRES[g] for g in movie["genre_ids"] if g in tm.GENRES)
    return f"{movie['title']}. {genres}. {(movie.get('overview') or '')[:800]}"


def score(films, plan, ref, related, topical, ratings, job):
    docs = [description(m) for m in films]
    prompts = [plan.phrase or "Movies similar to " + ref["title"]] if ref else [plan.phrase]
    if ref:
        prompts.append(description(ref))
    similarities = meaning.similarity(job, prompts, docs)
    tastes = {m["id"]: (affinity, why) for m, affinity, why in tm.recommend(films, ratings)}
    words = set(re.findall(r"[a-z]{3,}", plan.phrase)) - STOP
    terms = {tm.LANGUAGES.get(plan.language, "").lower()}
    terms.update(tm.GENRES[g].lower() for g in plan.include)
    words -= terms
    ranked, reasons = [], {}
    for i, movie in enumerate(films):
        mid = movie["id"]
        common = sorted(words.intersection(re.findall(r"[a-z]{3,}", docs[i].casefold())))
        lexical = len(common) / max(len(words), 1)
        match = similarities[0][i] if similarities is not None else lexical
        reference_match = 0
        if ref:
            reference_match = (similarities[1][i] if similarities is not None else
                               len(set(movie["genre_ids"]).intersection(ref["genre_ids"])) /
                               max(1, len(ref["genre_ids"])))
        taste, why = tastes.get(mid, (0, None))
        quality = min(movie["vote_average"], 10) / 10 * min(1, log1p(movie["vote_count"]) / 5)
        value = (match + 0.13 * lexical + 0.10 * quality + 0.10 * tanh(taste / 3)
                 + 0.50 * reference_match + 0.16 * (mid in related) + 0.22 * (mid in topical))
        ranked.append((value, movie))
        tags = [tm.GENRES[g] for g in movie["genre_ids"] if g in tm.GENRES]
        detail = " · ".join(tags[:3])
        if mid in topical:
            label = plan.topic.capitalize()
            detail = f"TMDB tags this film with “{plan.topic}”."
        elif ref and mid in related:
            label = "Like " + ref["title"]
            detail = f"TMDB lists this movie among titles related to {ref['title']}."
        elif common:
            label = "Story match"
            detail = "Matching words in this film’s title, genres or summary include " + ", ".join(common[:3]) + "."
        elif why and taste > 0:
            label, detail = why
        else:
            label = " · ".join(tags[:2]) or "Movie pick"
            detail = "Selected from matching movies using their summaries and genres."
        if why and taste > 0 and why[1] != detail:
            detail += " " + why[1]
        reasons[str(mid)] = (label, detail)
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    return [m for _, m in ranked], reasons, similarities is not None


def find(prompt, today, token, pool, ratings, watched):
    plan = parse(prompt, today)
    ref = lookup(plan, today, token)
    metadata = {"filters": labels(plan, ref, today), "mode": "", "warning": ""}
    job = meaning.prepare()
    entries, related, topical, partial = collect(plan, ref, today, token, pool)
    skip = set(ratings) | watched
    if ref:
        skip.add(ref["id"])
    films = [m for mid, m in entries.items() if mid not in skip]
    reasons = {}
    if films:
        films, reasons, neural = score(films, plan, ref, related, topical, ratings, job)
        metadata["mode"] = "MiniLM semantic search" if neural else "Keyword matching"
        if not neural:
            metadata["warning"] = "The AI model is unavailable. Showing matches by words, filters and ratings."
        if plan.minutes:
            films, timed_out = tm.verified_lengths(films, plan.minutes, token, pool)
            partial |= timed_out
    if partial:
        metadata["warning"] = (metadata["warning"] + " Some movie data couldn’t load. Try again.").strip()
    if not films:
        metadata["message"] = "No unseen matches in this selection. Try fewer genres or a wider time limit."
    return films[:12], reasons, metadata
