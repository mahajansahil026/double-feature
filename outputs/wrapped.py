"""All-time movie recap. Summarize validated ratings and watched cards once per film."""
from collections import Counter
from io import BytesIO
from math import cos, sin, pi
from pathlib import Path

if __package__:
    from .recent_movies import GENRES, LANGUAGES
else:
    from recent_movies import GENRES, LANGUAGES


BADGES = {
    28: "Adrenaline Seeker", 12: "Adrenaline Seeker", 878: "Mind-Bender",
    14: "Mind-Bender", 10749: "Hopeless Romantic", 9648: "Mystery Hunter",
    53: "Mystery Hunter", 80: "Mystery Hunter", 18: "Emotional Storyteller",
    35: "Comedy Fan", 16: "Animation Enthusiast", 27: "Thrill Seeker",
    99: "Curious Observer",
}


def summary(ratings, lists):
    # Stable sort preserves the newest entry first among films with equal stars.
    ordered = sorted(reversed(list(ratings)), key=lambda mid: -ratings[mid]["stars"])
    liked = [mid for mid in ordered if ratings[mid]["stars"] >= 4]
    watched = {mid: item["movie"] for mid, item in lists.items() if item["list"] == "watched"}
    films = {**watched, **{mid: item["movie"] for mid, item in ratings.items()}}
    genres = Counter()
    for mid in liked:
        genres.update(sorted(g for g in set(films[mid].get("genre_ids", [])) if g in GENRES))
    languages = Counter(m["original_language"] for m in films.values())
    top_genres = sorted(genres, key=lambda g: (-genres[g], GENRES[g]))
    top_languages = sorted(languages, key=lambda code: (-languages[code], code))
    favorite_languages = {films[mid]["original_language"] for mid in liked}
    best = top_genres[0] if top_genres else None
    leaders = [g for g in top_genres if genres[g] == genres[best]]
    if len(favorite_languages) >= 3:
        badge = "Global Explorer"
        why = f"Your favorites span {len(favorite_languages)} original languages."
    elif not liked:
        badge = "Cinema Scout"
        why = "Give a film four or five stars to show which stories you love."
    elif not best or len(leaders) >= 3:
        badge = "Cinema Connoisseur"
        why = ("Three or more genres share the lead in your favorites."
               if best else "Your favorites are on the board. Genre details are still missing.")
    else:
        badge = BADGES.get(best, "Cinema Connoisseur")
        why = (f"{GENRES[best]} and {GENRES[leaders[1]]} are tied at the top of your favorites."
               if len(leaders) == 2 else
               f"{GENRES[best]} appears in {genres[best]} of your {len(liked)} favorites.")
    # Unknown counts on older ratings are never treated as a lack of popularity.
    gems = [mid for mid in liked if type(films[mid].get("vote_count")) is int
            and 1 <= films[mid]["vote_count"] <= 500]
    gems.sort(key=lambda mid: films[mid]["vote_count"])
    return {
        "total": len(films), "rated": len(ordered), "watched": len(watched),
        "five": sum(item["stars"] == 5 for item in ratings.values()), "favorites": len(liked),
        "average": f"{sum(item['stars'] for item in ratings.values()) / len(ordered):.1f}" if ordered else "",
        "genres": [[GENRES[g], genres[g]] for g in top_genres[:3]],
        "joint": len(leaders) > 1,
        "languages": [[LANGUAGES.get(c, c.upper()), languages[c]] for c in top_languages[:3]],
        "languageCount": len(languages), "badge": badge, "why": why,
        "top": liked[:5], "gems": gems[:3],
        "covers": (liked or ordered or list(reversed(watched)))[:3],
    }


def portrait(stats):
    """Render a 9:16 PNG from totals and allowlisted labels, without fetching any artwork."""
    from PIL import Image, ImageDraw, ImageFont
    image = Image.new("RGB", (1080, 1920), "#100d20")
    draw = ImageDraw.Draw(image)
    font_path = Path(__file__).parent / "ui" / "dm-sans.woff2"

    def label(x, y, value, size, color="#fff7eb", weight=760, width=925):
        while True:
            try:
                font = ImageFont.truetype(str(font_path), size)
                font.set_variation_by_axes([weight])
            except (OSError, ValueError, AttributeError):
                font = ImageFont.load_default(size=size)
            if font.getlength(value) <= width or size <= 18:
                break
            size -= 2
        draw.text((x, y), value, font=font, fill=color, anchor="lt")

    # Concentric, off-centre grooves and the projection beam echo the story cover.
    gold, peach = "#ffcd5a", "#ff9075"
    for i in range(23):
        r = 745 - i * 25
        color = (128 + i * 5, 84 - i, 250 - i * 5)
        draw.ellipse((1020-r, 275-r, 1020+r, 275+r), outline=color, width=12)
    draw.polygon([(0, 180), (900, 345), (0, 590)], "#ff916b")
    draw.polygon([(0, 365), (900, 345), (0, 590)], gold)
    draw.polygon([(0, 500), (900, 345), (0, 590)], "#fff0af")
    for x, y, r in ((897, 342, 177), (671, 175, 52), (746, 531, 43)):
        draw.polygon([(x + cos(i*pi/8)*r*(0.27 if i % 2 else 1),
                       y + sin(i*pi/8)*r*(0.27 if i % 2 else 1)) for i in range(16)], "#fff7eb")
    draw.rectangle((0, 604, 1080, 1920), "#100d20")
    label(74, 68, "Double Feature", 56)
    label(78, 674, "WRAPPED    /    ALL TIME", 36, gold)
    label(75, 772, "My movie personality", 46, "#cec5ed", 500)
    words = stats["badge"].split()
    if len(words) == 1:
        words.insert(0, "The")
    label(70, 865, words[0], 147, weight=900)
    label(70, 1028, " ".join(words[1:]), 147, peach, 900)
    draw.line((76, 1230, 1004, 1230), fill="#544a69", width=2)
    for x, y, text, value in [
        (78, 1295, "FILMS RATED", stats["rated"]), (559, 1295, "FIVE STARS", stats["five"]),
        (78, 1515, "LANGUAGES", stats["languageCount"]), (559, 1515, "FAVORITES", stats["favorites"]),
    ]:
        label(x, y, str(value), 101, weight=860, width=430)
        label(x, y+118, text, 32, "#d2c7ee", 640)
    draw.line((76, 1740, 1004, 1740), fill="#544a69", width=2)
    label(76, 1802, "double-feature-sahil.streamlit.app", 43, gold)
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()
