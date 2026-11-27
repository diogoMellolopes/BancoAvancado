from api import get_top_anime
from database import Database

TOTAL_ANIMES = 10000

def main():
    db = None

    try:
        db = Database()
        db.verify_connection()
        db.create_constraints()
    finally:
        if db is not None:
            db.close()

if __name__ == "__main__":
    main()