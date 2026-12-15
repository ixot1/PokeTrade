from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import text
from database import get_db

app = FastAPI(title="PokeTrade API")

# Pozwala stronie w React komunikować się z tym backendem
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def root():
    return {"status": "ok", "message": "PokeTrade API działa!"}

@app.get("/cards")
def get_cards(db: Session = Depends(get_db)):
    query = text("""
        SELECT c.id_card, c.card_name, c.rarity, c.card_number, c.image_url,
               s.set_code, s.set_name
        FROM cards c
        JOIN card_sets s ON c.id_set = s.id_set
        WHERE c.is_active = TRUE
        ORDER BY c.id_card
    """)
    result = db.execute(query).mappings().all()
    return list(result)

@app.get("/listings")
def get_listings(db: Session = Depends(get_db)):
    query = text("""
        SELECT l.id_listing, l.type, l.price, l.description, l.status, l.created_at,
               up.nickname AS author_nickname, up.city AS author_city
        FROM listings l
        JOIN users u ON l.id_user = u.id_user
        JOIN user_profiles up ON u.id_user = up.id_user
        WHERE l.is_active = TRUE
        ORDER BY l.created_at DESC
    """)
    result = db.execute(query).mappings().all()
    return list(result)