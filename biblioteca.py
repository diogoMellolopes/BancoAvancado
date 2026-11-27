from database import DATABASE

class Biblioteca:
    USER_ID = "local_user"

    def __init__(self, database):
        self.db = database

    def criar_perfil(self):
        query = """
        CREATE CONSTRAINT user_id_unique IF NOT EXISTS
        FOR (u:User)
        REQUIRE u.id IS UNIQUE
        """

        with self.db.driver.session(database=DATABASE) as session:
            session.run(query).consume()

            session.run("""
                MERGE (u:User {id: $user_id})
                ON CREATE SET
                    u.name = 'Minha Biblioteca',
                    u.created_at = datetime()
            """, user_id=self.USER_ID).consume()

    def adicionar_assistido(self, mal_id):
        query = """
        MATCH (a:Anime {mal_id: $mal_id})
        MERGE (u:User {id: $user_id})

        OPTIONAL MATCH (u)-[r:PLAN_TO_WATCH]->(a)
        DELETE r

        MERGE (u)-[:WATCHED]->(a)

        RETURN a.mal_id AS mal_id
        """

        with self.db.driver.session(database=DATABASE) as session:
            result = session.run(
                query,
                mal_id=int(mal_id),
                user_id=self.USER_ID
            ).single()

            return result is not None

    def adicionar_para_assistir(self, mal_id):
        query = """
        MATCH (a:Anime {mal_id: $mal_id})
        MERGE (u:User {id: $user_id})

        OPTIONAL MATCH (u)-[r:WATCHED]->(a)
        DELETE r

        MERGE (u)-[:PLAN_TO_WATCH]->(a)

        RETURN a.mal_id AS mal_id
        """

        with self.db.driver.session(database=DATABASE) as session:
            result = session.run(
                query,
                mal_id=int(mal_id),
                user_id=self.USER_ID
            ).single()

            return result is not None

    def remover_da_biblioteca(self, mal_id):
        query = """
        MATCH (u:User {id: $user_id})
        MATCH (a:Anime {mal_id: $mal_id})

        OPTIONAL MATCH (u)-[r:WATCHED|PLAN_TO_WATCH]->(a)
        DELETE r

        RETURN a.mal_id AS mal_id
        """

        with self.db.driver.session(database=DATABASE) as session:
            result = session.run(
                query,
                mal_id=int(mal_id),
                user_id=self.USER_ID
            ).single()

            return result is not None

    def pesquisar_animes(self, termo, limite=30):
        query = """
        MATCH (a:Anime)
        WHERE
            toLower(coalesce(a.title, '')) CONTAINS toLower($termo)
            OR
            toLower(coalesce(a.title_english, '')) CONTAINS toLower($termo)

        RETURN
            a.mal_id AS mal_id,
            a.title AS title,
            a.title_english AS title_english,
            a.score AS score,
            a.type AS type,
            a.image_url AS image_url

        ORDER BY a.score DESC
        LIMIT $limite
        """

        with self.db.driver.session(database=DATABASE) as session:
            result = session.run(
                query,
                termo=termo.strip(),
                limite=limite
            )

            return [dict(record) for record in result]

    def consultar_biblioteca(self, status):
        relacionamentos = {
            "WATCHED": "WATCHED",
            "PLAN_TO_WATCH": "PLAN_TO_WATCH"
        }

        if status not in relacionamentos:
            raise ValueError("Status de biblioteca inválido.")

        relacionamento = relacionamentos[status]

        query = f"""
        MATCH (u:User {{id: $user_id}})
              -[:{relacionamento}]->(a:Anime)

        OPTIONAL MATCH (a)-[:HAS_GENRE]->(g:Genre)

        RETURN
            a.mal_id AS mal_id,
            a.title AS title,
            a.title_english AS title_english,
            a.score AS score,
            a.type AS type,
            a.image_url AS image_url,
            a.episodes AS episodes,
            collect(DISTINCT g.name) AS genres

        ORDER BY a.title
        """

        with self.db.driver.session(database=DATABASE) as session:
            result = session.run(
                query,
                user_id=self.USER_ID
            )

            return [dict(record) for record in result]

    def consultar_ids_biblioteca(self):
        query = """
        MATCH (u:User {id: $user_id})-[r:WATCHED|PLAN_TO_WATCH]->(a:Anime)
        RETURN collect(DISTINCT a.mal_id) AS ids
        """

        with self.db.driver.session(database=DATABASE) as session:
            result = session.run(
                query,
                user_id=self.USER_ID
            ).single()

            return result["ids"] if result else []

    def consultar_detalhes(self, mal_id):
        query = """
        MATCH (a:Anime {mal_id: $mal_id})

        OPTIONAL MATCH (a)-[:HAS_GENRE]->(g:Genre)
        OPTIONAL MATCH (a)-[:HAS_THEME]->(t:Theme)
        OPTIONAL MATCH (a)-[:TARGETS]->(d:Demographic)
        OPTIONAL MATCH (a)-[:ANIMATED_BY]->(s:Studio)
        OPTIONAL MATCH (a)-[:PRODUCED_BY]->(p:Producer)

        RETURN
            properties(a) AS anime,
            collect(DISTINCT g.name) AS genres,
            collect(DISTINCT t.name) AS themes,
            collect(DISTINCT d.name) AS demographics,
            collect(DISTINCT s.name) AS studios,
            collect(DISTINCT p.name) AS producers
        """

        with self.db.driver.session(database=DATABASE) as session:
            result = session.run(
                query,
                mal_id=int(mal_id)
            ).single()

            if result is None:
                return None

            return {
                "anime": dict(result["anime"]),
                "genres": result["genres"],
                "themes": result["themes"],
                "demographics": result["demographics"],
                "studios": result["studios"],
                "producers": result["producers"]
            }