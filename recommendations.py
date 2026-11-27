from database import DATABASE
from api import get_related_anime_ids, get_related_anime

WEIGHTS = {
    "genres": 2,
    "themes": 4,
    "demographics": 3,
    "studios": 2,
    "producers": 1
}

USER_ID = "local_user"
CONTINUATION_RELATIONS = {
    "prequel",
    "parent story"
}
_RELATION_CACHE = {}

QUERY_RECOMMENDATIONS = """
MATCH (source:Anime {mal_id: $mal_id})
MATCH (source)-[]->(feature)<-[]-(candidate:Anime)
WHERE candidate <> source
  AND NOT (candidate.mal_id IN $excluded_ids)
  AND ($exclude_movies = false OR coalesce(candidate.type, '') <> 'Movie')
  AND (
      $exclude_specials = false
      OR NOT coalesce(candidate.type, '') IN ['Special', 'OVA', 'ONA']
  )

WITH DISTINCT source, candidate

WITH
    candidate,
    [(source)-[:HAS_GENRE]->(g:Genre)<-[:HAS_GENRE]-(candidate) | g.name] AS sharedGenres,
    [(source)-[:HAS_THEME]->(t:Theme)<-[:HAS_THEME]-(candidate) | t.name] AS sharedThemes,
    [(source)-[:TARGETS]->(d:Demographic)<-[:TARGETS]-(candidate) | d.name] AS sharedDemographics,
    [(source)-[:ANIMATED_BY]->(s:Studio)<-[:ANIMATED_BY]-(candidate) | s.name] AS sharedStudios,
    [(source)-[:PRODUCED_BY]->(p:Producer)<-[:PRODUCED_BY]-(candidate) | p.name] AS sharedProducers

WITH
    candidate,
    sharedGenres,
    sharedThemes,
    sharedDemographics,
    sharedStudios,
    sharedProducers,
    size(sharedGenres) * $weight_genres +
    size(sharedThemes) * $weight_themes +
    size(sharedDemographics) * $weight_demographics +
    size(sharedStudios) * $weight_studios +
    size(sharedProducers) * $weight_producers AS similarity

RETURN
    candidate.mal_id AS mal_id,
    candidate.title AS title,
    candidate.score AS score,
    candidate.type AS type,
    candidate.image_url AS image_url,
    candidate.image_small_url AS image_small_url,
    candidate.image_large_url AS image_large_url,
    similarity AS similarity,
    sharedGenres AS shared_genres,
    sharedThemes AS shared_themes,
    sharedDemographics AS shared_demographics,
    sharedStudios AS shared_studios,
    sharedProducers AS shared_producers

ORDER BY similarity DESC, score DESC, mal_id ASC
SKIP $candidate_skip
LIMIT $candidate_limit
"""

QUERY_LIBRARY_RECOMMENDATIONS = """
MATCH (u:User {id: $user_id})-[:WATCHED]->(source:Anime)
WITH collect(source) AS watched
WHERE size(watched) > 0

UNWIND watched AS source

MATCH (source)-[]->(feature)<-[]-(candidate:Anime)

WHERE NOT (candidate.mal_id IN $excluded_ids)
  AND ($exclude_movies = false OR coalesce(candidate.type, '') <> 'Movie')
  AND (
      $exclude_specials = false
      OR NOT coalesce(candidate.type, '') IN ['Special', 'OVA', 'ONA']
  )

WITH DISTINCT watched, candidate

WITH
    watched,
    candidate,
    size(watched) AS watched_count,

    reduce(
        acc = [],
        source IN watched |
        acc + [
            (source)-[:HAS_GENRE]->(g:Genre)<-[:HAS_GENRE]-(candidate)
            | g.name
        ]
    ) AS allGenres,

    reduce(
        acc = [],
        source IN watched |
        acc + [
            (source)-[:HAS_THEME]->(t:Theme)<-[:HAS_THEME]-(candidate)
            | t.name
        ]
    ) AS allThemes,

    reduce(
        acc = [],
        source IN watched |
        acc + [
            (source)-[:TARGETS]->(d:Demographic)<-[:TARGETS]-(candidate)
            | d.name
        ]
    ) AS allDemographics,

    reduce(
        acc = [],
        source IN watched |
        acc + [
            (source)-[:ANIMATED_BY]->(s:Studio)<-[:ANIMATED_BY]-(candidate)
            | s.name
        ]
    ) AS allStudios,

    reduce(
        acc = [],
        source IN watched |
        acc + [
            (source)-[:PRODUCED_BY]->(p:Producer)<-[:PRODUCED_BY]-(candidate)
            | p.name
        ]
    ) AS allProducers

WITH
    candidate,
    watched_count,

    allGenres,
    allThemes,
    allDemographics,
    allStudios,
    allProducers,

    reduce(
        unique = [],
        item IN allGenres |
        CASE WHEN item IN unique THEN unique ELSE unique + item END
    ) AS sharedGenres,

    reduce(
        unique = [],
        item IN allThemes |
        CASE WHEN item IN unique THEN unique ELSE unique + item END
    ) AS sharedThemes,

    reduce(
        unique = [],
        item IN allDemographics |
        CASE WHEN item IN unique THEN unique ELSE unique + item END
    ) AS sharedDemographics,

    reduce(
        unique = [],
        item IN allStudios |
        CASE WHEN item IN unique THEN unique ELSE unique + item END
    ) AS sharedStudios,

    reduce(
        unique = [],
        item IN allProducers |
        CASE WHEN item IN unique THEN unique ELSE unique + item END
    ) AS sharedProducers

WITH
    candidate,
    sharedGenres,
    sharedThemes,
    sharedDemographics,
    sharedStudios,
    sharedProducers,

    (
        toFloat(size(allGenres)) / watched_count * $weight_genres +
        toFloat(size(allThemes)) / watched_count * $weight_themes +
        toFloat(size(allDemographics)) / watched_count * $weight_demographics +
        toFloat(size(allStudios)) / watched_count * $weight_studios +
        toFloat(size(allProducers)) / watched_count * $weight_producers
    ) AS similarity

RETURN
    candidate.mal_id AS mal_id,
    candidate.title AS title,
    candidate.score AS score,
    candidate.type AS type,
    candidate.image_url AS image_url,
    candidate.image_small_url AS image_small_url,
    candidate.image_large_url AS image_large_url,
    similarity AS similarity,
    sharedGenres AS shared_genres,
    sharedThemes AS shared_themes,
    sharedDemographics AS shared_demographics,
    sharedStudios AS shared_studios,
    sharedProducers AS shared_producers

ORDER BY similarity DESC, score DESC, mal_id ASC
SKIP $candidate_skip
LIMIT $candidate_limit
"""

def _get_candidate_relations(mal_id):
    if mal_id not in _RELATION_CACHE:
        _RELATION_CACHE[mal_id] = get_related_anime(mal_id) or []

    return _RELATION_CACHE[mal_id]

def _candidate_has_continuation_relation(mal_id):
    relation_names = {
        str(item.get("relation", "")).strip().casefold()
        for item in _get_candidate_relations(mal_id)
    }

    return bool(relation_names & CONTINUATION_RELATIONS)

def _apply_relation_filters(
    recommendations,
    limit,
    exclude_sequels=False,
    exclude_related_titles=False
):
    if not exclude_sequels and not exclude_related_titles:
        return recommendations[:limit]

    filtered = []

    for candidate in recommendations:
        mal_id = candidate["mal_id"]

        if exclude_sequels:
            if _candidate_has_continuation_relation(mal_id):
                continue

        if exclude_related_titles:
            if _get_candidate_relations(mal_id):
                continue

        filtered.append(candidate)

        if len(filtered) >= limit:
            break

    return filtered

def _fetch_filtered_recommendations(
    session,
    query,
    parameters,
    limit,
    exclude_sequels=False,
    exclude_related_titles=False
):
    recommendations = []
    candidate_skip = 0
    candidate_limit = parameters["candidate_limit"]

    while len(recommendations) < limit:

        parameters["candidate_skip"] = candidate_skip

        result = session.run(query, parameters)
        candidates = result.data()

        if not candidates:
            break

        candidate_skip += len(candidates)

        remaining = limit - len(recommendations)

        filtered = _apply_relation_filters(
            candidates,
            remaining,
            exclude_sequels,
            exclude_related_titles
        )

        recommendations.extend(filtered)
        if len(candidates) < candidate_limit:
            break

    return recommendations[:limit]

def _build_parameters(
    limit,
    excluded_ids,
    exclude_movies,
    exclude_sequels,
    exclude_specials,
    exclude_related_titles
):
    if exclude_sequels or exclude_related_titles:
        candidate_limit = 100
    else:
        candidate_limit = limit

    return {
        "excluded_ids": list(excluded_ids),
        "candidate_limit": candidate_limit,
        "candidate_skip": 0,
        "exclude_movies": exclude_movies,
        "exclude_specials": exclude_specials,
        "weight_genres": WEIGHTS["genres"],
        "weight_themes": WEIGHTS["themes"],
        "weight_demographics": WEIGHTS["demographics"],
        "weight_studios": WEIGHTS["studios"],
        "weight_producers": WEIGHTS["producers"]
    }

def recommend_anime(
    db,
    mal_id,
    include_related=True,
    limit=10,
    *,
    exclude_movies=False,
    exclude_sequels=False,
    exclude_specials=False,
    exclude_related_titles=False
):
    excluded_ids = {mal_id}

    if not include_related:
        excluded_ids.update(get_related_anime_ids(mal_id))

    parameters = _build_parameters(
        limit,
        excluded_ids,
        exclude_movies,
        exclude_sequels,
        exclude_specials,
        exclude_related_titles
    )

    parameters["mal_id"] = mal_id

    with db.driver.session(database=DATABASE) as session:
        source_exists = session.run(
            """
            MATCH (a:Anime {mal_id: $mal_id})
            RETURN count(a) > 0 AS exists
            """,
            mal_id=mal_id
        ).single()["exists"]

        recommendations = _fetch_filtered_recommendations(
            session,
            QUERY_RECOMMENDATIONS,
            parameters,
            limit,
            exclude_sequels,
            exclude_related_titles
        )

    return recommendations

def recommend_from_library(
    db,
    user_id=USER_ID,
    limit=10,
    *,
    exclude_movies=False,
    exclude_sequels=False,
    exclude_specials=False,
    exclude_related_titles=False
):
    with db.driver.session(database=DATABASE) as session:
        library_result = session.run(
            """
            MATCH (u:User {id: $user_id})
            OPTIONAL MATCH (u)-[:WATCHED|PLAN_TO_WATCH]->(a:Anime)
            RETURN collect(a.mal_id) AS excluded_ids
            """,
            user_id=user_id
        ).single()

        excluded_ids = set(
            library_result["excluded_ids"] or []
        )
        watched_result = session.run(
            """
            MATCH (u:User {id: $user_id})-[:WATCHED]->(a:Anime)
            RETURN count(a) AS total
            """,
            user_id=user_id
        ).single()

        watched_count = watched_result["total"]

        if watched_count == 0:
            return []

        parameters = _build_parameters(
            limit,
            excluded_ids,
            exclude_movies,
            exclude_sequels,
            exclude_specials,
            exclude_related_titles
        )

        parameters["user_id"] = user_id

        recommendations = _fetch_filtered_recommendations(
            session,
            QUERY_LIBRARY_RECOMMENDATIONS,
            parameters,
            limit,
            exclude_sequels,
            exclude_related_titles
        )

    return recommendations