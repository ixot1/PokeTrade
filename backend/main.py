from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, DBAPIError
from typing import Optional
import hashlib

from database import get_db
from schemas import ListingCreate, OfferCreate, UserCreate, UserProfileUpdate, UserLogin

app = FastAPI(
    title="PokeTrade API",
    description="Backend aplikacji do wymiany, sprzedaży i zakupu kart kolekcjonerskich Pokémon TCG.",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["Status"])
def root():
    return {"status": "ok", "message": "PokeTrade API działa poprawnie!"}


# =====================================================================
# TRANSAKCJA 1: Dodanie nowego ogłoszenia (listings + karty powiązane)
# =====================================================================
@app.post(
    "/listings",
    status_code=201,
    tags=["Transakcje z dokumentacji"],
    responses={
        400: {"description": "Błędna konfiguracja ogłoszenia, duplikaty kart lub naruszenie więzów bazy"},
        404: {"description": "Nieaktywny/nieistniejący użytkownik, karta lub stan karty"},
    }
)
def create_listing(payload: ListingCreate, db: Session = Depends(get_db)):
    """
    **Transakcja 1:** Atomowo dodaje nowe ogłoszenie do tabeli `listings`
    oraz powiązane karty do `listing_offered_cards` i/lub `listing_wanted_cards`.
    """
    try:
        # Walidacja 0: Spójność typu ogłoszenia z listami kart oraz ceną
        if not payload.offered_cards and not payload.wanted_card_ids:
            raise HTTPException(
                status_code=400,
                detail="Ogłoszenie musi zawierać co najmniej jedną kartę oferowaną lub poszukiwaną."
            )

        if payload.type == "WTS" and not payload.offered_cards:
            raise HTTPException(
                status_code=400,
                detail="Ogłoszenie typu WTS musi zawierać co najmniej jedną oferowaną kartę."
            )

        if payload.type == "WTB" and not payload.wanted_card_ids:
            raise HTTPException(
                status_code=400,
                detail="Ogłoszenie typu WTB musi zawierać co najmniej jedną poszukiwaną kartę."
            )

        if payload.type == "WTT":
            if payload.price is not None:
                raise HTTPException(
                    status_code=400,
                    detail="Ogłoszenie typu WTT (wymiana) nie powinno mieć ustawionej ceny (price)."
                )
            if not payload.offered_cards or not payload.wanted_card_ids:
                raise HTTPException(
                    status_code=400,
                    detail="Ogłoszenie typu WTT powinno określać zarówno karty oferowane, jak i poszukiwane."
                )

        # Walidacja 1: Czy użytkownik istnieje i jest aktywny
        user = db.execute(
            text("SELECT id_user FROM users WHERE id_user = :id AND is_active = TRUE"),
            {"id": payload.id_user}
        ).first()
        if not user:
            raise HTTPException(status_code=404, detail=f"Użytkownik o ID {payload.id_user} nie istnieje lub jest nieaktywny.")

        # Walidacja 2: Brak duplikatów oraz istnienie kart i stanów w bazie
        seen_offered = set()
        for item in payload.offered_cards:
            pair_key = (item.id_card, item.id_condition)
            if pair_key in seen_offered:
                raise HTTPException(
                    status_code=400,
                    detail=f"Zduplikowana karta (id_card={item.id_card}) w tym samym stanie (id_condition={item.id_condition}) w ofercie."
                )
            seen_offered.add(pair_key)

            card_exists = db.execute(
                text("SELECT id_card FROM cards WHERE id_card = :id AND is_active = TRUE"),
                {"id": item.id_card}
            ).first()
            if not card_exists:
                raise HTTPException(status_code=404, detail=f"Karta o ID {item.id_card} nie istnieje w katalogu.")

            cond_exists = db.execute(
                text("SELECT id_condition FROM conditions WHERE id_condition = :id AND is_active = TRUE"),
                {"id": item.id_condition}
            ).first()
            if not cond_exists:
                raise HTTPException(status_code=404, detail=f"Stan karty o ID {item.id_condition} nie istnieje.")

        seen_wanted = set()
        for card_id in payload.wanted_card_ids:
            if card_id in seen_wanted:
                raise HTTPException(
                    status_code=400,
                    detail=f"Zduplikowana poszukiwana karta o ID {card_id}."
                )
            seen_wanted.add(card_id)

            card_exists = db.execute(
                text("SELECT id_card FROM cards WHERE id_card = :id AND is_active = TRUE"),
                {"id": card_id}
            ).first()
            if not card_exists:
                raise HTTPException(status_code=404, detail=f"Poszukiwana karta o ID {card_id} nie istnieje w katalogu.")

        # Wykonanie właściwej transakcji INSERT ... RETURNING id_listing
        new_listing_row = db.execute(
            text("""
                INSERT INTO listings (id_user, type, price, description, status, is_active, created_at, updated_at)
                VALUES (:id_user, :type, :price, :description, 'ACTIVE', TRUE, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                RETURNING id_listing
            """),
            {
                "id_user": payload.id_user,
                "type": payload.type,
                "price": payload.price,
                "description": payload.description
            }
        ).first()

        new_id = new_listing_row.id_listing

        for item in payload.offered_cards:
            db.execute(
                text("""
                    INSERT INTO listing_offered_cards (id_listing, id_card, id_condition, quantity, created_at)
                    VALUES (:id_listing, :id_card, :id_condition, :quantity, CURRENT_TIMESTAMP)
                """),
                {
                    "id_listing": new_id,
                    "id_card": item.id_card,
                    "id_condition": item.id_condition,
                    "quantity": item.quantity
                }
            )

        for card_id in payload.wanted_card_ids:
            db.execute(
                text("""
                    INSERT INTO listing_wanted_cards (id_listing, id_card, created_at)
                    VALUES (:id_listing, :id_card, CURRENT_TIMESTAMP)
                """),
                {"id_listing": new_id, "id_card": card_id}
            )

        db.commit()
        return {"message": "Ogłoszenie zostało dodane.", "id_listing": new_id}

    except HTTPException:
        db.rollback()
        raise
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Naruszenie więzów spójności bazy danych: {str(e.orig)}")


# =====================================================================
# TRANSAKCJA 2: Agregacja rynku kart (JOIN, GROUP BY, HAVING)
# =====================================================================
@app.get("/market/stats", tags=["Transakcje z dokumentacji"])
def get_market_stats(
    set_name: str = Query(default="Scarlet & Violet—151", description="Nazwa zestawu kart (np. 'Scarlet & Violet—151')"),
    min_listings: int = Query(default=2, ge=1, description="Minimalna liczba aktywnych ogłoszeń (klauzula HAVING)"),
    db: Session = Depends(get_db)
):
    """
    **Transakcja 2:** Generuje podsumowanie cenowe (MIN, MAX, AVG) dla aktywnych ogłoszeń WTS
    z wybranego zestawu, wykorzystując `JOIN`, `GROUP BY` oraz `HAVING COUNT(l.id_listing) >= min_listings`.
    """
    query = text("""
        SELECT 
            c.card_name,
            cs.set_name,
            cond.code AS condition_code,
            COUNT(l.id_listing) AS total_active_listings,
            MIN(l.price) AS min_price,
            MAX(l.price) AS max_price,
            ROUND(AVG(l.price), 2) AS avg_price
        FROM listings l
        JOIN listing_offered_cards loc ON l.id_listing = loc.id_listing
        JOIN cards c ON loc.id_card = c.id_card
        JOIN card_sets cs ON c.id_set = cs.id_set
        JOIN conditions cond ON loc.id_condition = cond.id_condition
        WHERE l.status = 'ACTIVE' 
          AND l.is_active = TRUE 
          AND l.type = 'WTS'
          AND cs.set_name = :set_name
        GROUP BY 
            c.card_name, 
            cs.set_name, 
            cond.code
        HAVING COUNT(l.id_listing) >= :min_listings
        ORDER BY avg_price DESC
    """)
    result = db.execute(query, {"set_name": set_name, "min_listings": min_listings}).mappings().all()
    return list(result)


# =====================================================================
# TRANSAKCJA 3: Procedura akceptacji oferty
# =====================================================================
@app.post(
    "/listings/{id_listing}/accept/{id_offer}",
    tags=["Transakcje z dokumentacji"],
    responses={
        400: {"description": "Ogłoszenie nie jest ACTIVE, oferta nie jest aktywna lub błąd procedury SQL"},
        403: {"description": "Brak uprawnień (użytkownik nie jest autorem ogłoszenia)"},
        404: {"description": "Ogłoszenie lub oferta nie istnieje albo oferta nie należy do ogłoszenia"},
    }
)
def accept_offer(
    id_listing: int,
    id_offer: int,
    id_user: int = Query(..., gt=0, description="ID autora ogłoszenia akceptującego ofertę"),
    db: Session = Depends(get_db)
):
    """
    **Transakcja 3:** Waliduje ogłoszenie, autora i ofertę, a następnie wywołuje
    procedurę składowaną `accept_offer_and_close_listing`, która zamyka ogłoszenie
    (`COMPLETED`), zatwierdza wybraną ofertę i dezaktywuje pozostałe.
    """
    listing = db.execute(
        text("SELECT id_listing, id_user, status, is_active FROM listings WHERE id_listing = :id"),
        {"id": id_listing}
    ).first()

    if not listing or not listing.is_active:
        raise HTTPException(
            status_code=404,
            detail=f"Aktywne ogłoszenie o ID {id_listing} nie istnieje."
        )

    if listing.id_user != id_user:
        raise HTTPException(
            status_code=403,
            detail="Tylko autor ogłoszenia może zaakceptować ofertę."
        )

    if listing.status != "ACTIVE":
        raise HTTPException(
            status_code=400,
            detail=f"Nie można zaakceptować oferty — ogłoszenie ma status {listing.status}."
        )

    offer = db.execute(
        text("SELECT id_offer, id_listing, is_active FROM offers WHERE id_offer = :id_offer"),
        {"id_offer": id_offer}
    ).first()

    if not offer or offer.id_listing != id_listing:
        raise HTTPException(
            status_code=404,
            detail=f"Oferta o ID {id_offer} nie istnieje w ogłoszeniu {id_listing}."
        )

    if not offer.is_active:
        raise HTTPException(
            status_code=400,
            detail=f"Oferta o ID {id_offer} jest już nieaktywna."
        )

    try:
        db.execute(
            text("CALL accept_offer_and_close_listing(:p_id_listing, :p_id_offer)"),
            {"p_id_listing": id_listing, "p_id_offer": id_offer}
        )
        db.commit()
        return {
            "message": f"Oferta {id_offer} została zaakceptowana, a ogłoszenie {id_listing} zamknięte (COMPLETED)."
        }
    except DBAPIError as e:
        db.rollback()
        error_msg = str(e.orig).split("\n")[0] if e.orig else str(e)
        raise HTTPException(status_code=400, detail=error_msg)


# =====================================================================
# POZOSTAŁE ENDPOINTY UŻYTKOWE 
# =====================================================================
@app.get("/cards", tags=["Katalog i ogłoszenia"])
def get_cards(
    set_code: Optional[str] = Query(default=None, description="Filtruj po kodzie zestawu (np. MEW)"),
    rarity: Optional[str] = Query(default=None, description="Filtruj po rzadkości karty (np. Illustration Rare)"),
    search: Optional[str] = Query(default=None, description="Szukaj po fragmencie nazwy lub numeru karty (np. Pikachu, 173/165)"),
    db: Session = Depends(get_db)
):
    """Pobiera katalog aktywnych kart wraz z nazwą zestawu. Bez parametrów zwraca wszystkie karty."""
    sql = """
        SELECT c.id_card, c.card_name, c.rarity, c.card_number, c.image_url,
               s.set_code, s.set_name
        FROM cards c
        JOIN card_sets s ON c.id_set = s.id_set
        WHERE c.is_active = TRUE
    """
    params = {}

    if set_code:
        sql += " AND s.set_code ILIKE :set_code"
        params["set_code"] = set_code

    if rarity:
        sql += " AND c.rarity ILIKE :rarity"
        params["rarity"] = f"%{rarity}%"

    if search:
        sql += " AND (c.card_name ILIKE :search OR c.card_number ILIKE :search)"
        params["search"] = f"%{search}%"

    sql += " ORDER BY c.id_card"
    return list(db.execute(text(sql), params).mappings().all())


@app.get("/listings", tags=["Katalog i ogłoszenia"])
def get_listings(
    listing_type: Optional[str] = Query(default=None, pattern="^(WTS|WTT|WTB)$", description="Filtruj po typie: WTS, WTT lub WTB"),
    status: Optional[str] = Query(default="ACTIVE", pattern="^(ACTIVE|COMPLETED|CANCELLED)$", description="Filtruj po statusie: ACTIVE, COMPLETED lub CANCELLED"),
    city: Optional[str] = Query(default=None, description="Filtruj po mieście autora (np. Wrocław)"),
    include_inactive: bool = Query(default=False, description="Czy uwzględnić ogłoszenia z is_active = FALSE (np. anulowane)"),
    db: Session = Depends(get_db)
):
    """Pobiera listę ogłoszeń wraz z danymi profilu autora i obsługą filtrów."""
    sql = """
        SELECT l.id_listing, l.type, l.price, l.description, l.status, l.is_active, l.created_at,
               up.nickname AS author_nickname, up.city AS author_city
        FROM listings l
        JOIN users u ON l.id_user = u.id_user
        JOIN user_profiles up ON u.id_user = up.id_user
        WHERE 1=1
    """
    params = {}

    if not include_inactive:
        sql += " AND l.is_active = TRUE"

    if status:
        sql += " AND l.status = :status"
        params["status"] = status

    if listing_type:
        sql += " AND l.type = :listing_type"
        params["listing_type"] = listing_type

    if city:
        sql += " AND up.city ILIKE :city"
        params["city"] = f"%{city}%"

    sql += " ORDER BY l.created_at DESC"
    return list(db.execute(text(sql), params).mappings().all())


@app.get("/listings/{id_listing}", tags=["Katalog i ogłoszenia"])
def get_listing_details(id_listing: int, db: Session = Depends(get_db)):
    """Pobiera szczegóły ogłoszenia wraz z kartami oferowanymi, poszukiwanymi i złożonymi ofertami."""
    listing = db.execute(
        text("""
            SELECT l.id_listing, l.id_user, l.type, l.price, l.description, l.status, l.created_at,
                   up.nickname AS author_nickname, up.discord_handle, up.city
            FROM listings l
            JOIN user_profiles up ON l.id_user = up.id_user
            WHERE l.id_listing = :id AND l.is_active = TRUE
        """),
        {"id": id_listing}
    ).mappings().first()

    if not listing:
        raise HTTPException(status_code=404, detail="Ogłoszenie nie zostało znalezione.")

    offered = db.execute(
        text("""
            SELECT c.id_card, c.card_name, c.card_number, c.image_url, cond.code AS condition, loc.quantity
            FROM listing_offered_cards loc
            JOIN cards c ON loc.id_card = c.id_card
            JOIN conditions cond ON loc.id_condition = cond.id_condition
            WHERE loc.id_listing = :id
        """),
        {"id": id_listing}
    ).mappings().all()

    wanted = db.execute(
        text("""
            SELECT c.id_card, c.card_name, c.card_number, c.image_url
            FROM listing_wanted_cards lwc
            JOIN cards c ON lwc.id_card = c.id_card
            WHERE lwc.id_listing = :id
        """),
        {"id": id_listing}
    ).mappings().all()

    offers = db.execute(
        text("""
            SELECT o.id_offer, o.id_buyer, up.nickname AS buyer_nickname, o.message, o.offered_price, o.is_active, o.created_at
            FROM offers o
            JOIN user_profiles up ON o.id_buyer = up.id_user
            WHERE o.id_listing = :id
            ORDER BY o.created_at DESC
        """),
        {"id": id_listing}
    ).mappings().all()

    return {
        **dict(listing),
        "offered_cards": list(offered),
        "wanted_cards": list(wanted),
        "offers": list(offers)
    }


@app.post(
    "/listings/{id_listing}/offers",
    status_code=201,
    tags=["Oferty i użytkownicy"],
    responses={
        400: {"description": "Niepoprawny status ogłoszenia, oferta własna, brak ceny lub duplikat aktywnej oferty"},
        404: {"description": "Ogłoszenie lub kupujący nie istnieje albo jest nieaktywny"},
    }
)
def create_offer(id_listing: int, payload: OfferCreate, db: Session = Depends(get_db)):
    """
    Składa ofertę pod wybranym ogłoszeniem z walidacją ogłoszenia, autora,
    kupującego, spójności ceny z typem ogłoszenia oraz blokadą duplikatów aktywnych ofert.
    """
    listing = db.execute(
        text("SELECT id_listing, id_user, type, status, is_active FROM listings WHERE id_listing = :id"),
        {"id": id_listing}
    ).first()

    if not listing or not listing.is_active:
        raise HTTPException(status_code=404, detail="Ogłoszenie nie istnieje.")
    if listing.status != "ACTIVE":
        raise HTTPException(
            status_code=400,
            detail=f"Nie można złożyć oferty — ogłoszenie ma status {listing.status}."
        )
    if listing.id_user == payload.id_buyer:
        raise HTTPException(status_code=400, detail="Nie możesz złożyć oferty pod własnym ogłoszeniem.")

    if listing.type in ("WTS", "WTB") and payload.offered_price is None:
        raise HTTPException(
            status_code=400,
            detail=f"Dla ogłoszenia typu {listing.type} wymagane jest podanie kwoty (offered_price)."
        )

    if listing.type == "WTT" and payload.offered_price is not None:
        raise HTTPException(
            status_code=400,
            detail="Dla ogłoszenia typu WTT (wymiana) nie należy podawać kwoty (offered_price)."
        )

    buyer = db.execute(
        text("SELECT id_user FROM users WHERE id_user = :id AND is_active = TRUE"),
        {"id": payload.id_buyer}
    ).first()
    if not buyer:
        raise HTTPException(status_code=404, detail="Kupujący o podanym ID nie istnieje.")

    existing_active_offer = db.execute(
        text("""
            SELECT id_offer FROM offers
            WHERE id_listing = :id_listing AND id_buyer = :id_buyer AND is_active = TRUE
        """),
        {"id_listing": id_listing, "id_buyer": payload.id_buyer}
    ).first()
    if existing_active_offer:
        raise HTTPException(
            status_code=400,
            detail="Masz już aktywną ofertę pod tym ogłoszeniem."
        )

    try:
        new_offer = db.execute(
            text("""
                INSERT INTO offers (id_listing, id_buyer, message, offered_price, is_active, created_at, updated_at)
                VALUES (:id_listing, :id_buyer, :message, :offered_price, TRUE, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                RETURNING id_offer
            """),
            {
                "id_listing": id_listing,
                "id_buyer": payload.id_buyer,
                "message": payload.message,
                "offered_price": payload.offered_price
            }
        ).first()
        db.commit()

        return {"message": "Oferta została wysłana.", "id_offer": new_offer.id_offer}
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Naruszenie więzów spójności bazy danych: {str(e.orig)}")


@app.post("/users", status_code=201, tags=["Oferty i użytkownicy"])
def register_user(payload: UserCreate, db: Session = Depends(get_db)):
    """Rejestruje nowego użytkownika i tworzy jego profil"""
    try:
        password_hash = hashlib.sha256(payload.password.encode()).hexdigest()
        user_row = db.execute(
            text("""
                INSERT INTO users (email, password_hash)
                VALUES (:email, :password_hash)
                RETURNING id_user
            """),
            {"email": payload.email, "password_hash": password_hash}
        ).first()

        db.execute(
            text("""
                INSERT INTO user_profiles (id_user, nickname, discord_handle, city, bio)
                VALUES (:id_user, :nickname, :discord_handle, :city, :bio)
            """),
            {
                "id_user": user_row.id_user,
                "nickname": payload.nickname,
                "discord_handle": payload.discord_handle,
                "city": payload.city,
                "bio": payload.bio
            }
        )
        db.commit()
        return {"message": "Konto i profil zostały utworzone.", "id_user": user_row.id_user}
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Podany adres e-mail lub pseudonim (nickname) jest już zajęty.")

@app.get("/users", tags=["Oferty i użytkownicy"])
def get_users(
    include_inactive: bool = Query(default=False, description="Czy uwzględnić nieaktywnych użytkowników"),
    db: Session = Depends(get_db)
):
    """Pobiera listę użytkowników wraz z danymi ich profili (bez hasła)."""
    sql = """
        SELECT u.id_user, u.email, u.is_active, u.created_at,
               up.nickname, up.discord_handle, up.city, up.bio
        FROM users u
        LEFT JOIN user_profiles up ON u.id_user = up.id_user
    """
    params = {}
    if not include_inactive:
        sql += " WHERE u.is_active = TRUE"

    sql += " ORDER BY u.id_user"
    return list(db.execute(text(sql), params).mappings().all())


@app.delete("/listings/{id_listing}", tags=["Katalog i ogłoszenia"])
def cancel_listing(
    id_listing: int,
    id_user: int = Query(..., gt=0, description="ID użytkownika próbującego anulować ogłoszenie"),
    db: Session = Depends(get_db)
):
    """
    Miękko usuwa / anuluje ogłoszenie (`status = 'CANCELLED'`, `is_active = FALSE`).
    Sprawdza autora ogłoszenia oraz blokuje anulowanie nieistniejących,
    już nieaktywnych, anulowanych lub zamkniętych (COMPLETED) ogłoszeń.
    """
    listing = db.execute(
        text("SELECT id_listing, id_user, status, is_active FROM listings WHERE id_listing = :id"),
        {"id": id_listing}
    ).first()

    if not listing:
        raise HTTPException(
            status_code=404,
            detail=f"Ogłoszenie o ID {id_listing} nie istnieje."
        )

    if listing.id_user != id_user:
        raise HTTPException(
            status_code=403,
            detail="Tylko autor ogłoszenia może je anulować."
        )

    if not listing.is_active:
        raise HTTPException(
            status_code=400,
            detail=f"Ogłoszenie o ID {id_listing} jest już nieaktywne."
        )

    if listing.status == "COMPLETED":
        raise HTTPException(
            status_code=400,
            detail="Nie można anulować ogłoszenia, które ma już status COMPLETED."
        )

    if listing.status == "CANCELLED":
        raise HTTPException(
            status_code=400,
            detail="Ogłoszenie jest już anulowane (CANCELLED)."
        )

    db.execute(
        text("""
            UPDATE listings
            SET status = 'CANCELLED', is_active = FALSE, updated_at = CURRENT_TIMESTAMP
            WHERE id_listing = :id
        """),
        {"id": id_listing}
    )
    db.commit()

    return {"message": f"Ogłoszenie {id_listing} zostało anulowane."}

@app.post(
    "/listings/{id_listing}/restore",
    tags=["Katalog i ogłoszenia"],
    responses={
        400: {"description": "Ogłoszenie jest już aktywne, ma status COMPLETED lub nie jest anulowane"},
        403: {"description": "Brak uprawnień (użytkownik nie jest autorem ogłoszenia)"},
        404: {"description": "Ogłoszenie nie istnieje"},
    }
)
def restore_listing(
    id_listing: int,
    id_user: int = Query(..., gt=0, description="ID autora przywracającego ogłoszenie"),
    db: Session = Depends(get_db)
):
    """
    Przywraca wcześniej anulowane ogłoszenie (`status = 'ACTIVE'`, `is_active = TRUE`).
    Sprawdza autora ogłoszenia oraz blokuje przywracanie ogłoszeń nieistniejących,
    zamkniętych (COMPLETED) lub niebędących w stanie CANCELLED.
    """
    listing = db.execute(
        text("SELECT id_listing, id_user, status, is_active FROM listings WHERE id_listing = :id"),
        {"id": id_listing}
    ).first()

    if not listing:
        raise HTTPException(
            status_code=404,
            detail=f"Ogłoszenie o ID {id_listing} nie istnieje."
        )

    if listing.id_user != id_user:
        raise HTTPException(
            status_code=403,
            detail="Tylko autor ogłoszenia może je przywrócić."
        )

    if listing.status == "COMPLETED":
        raise HTTPException(
            status_code=400,
            detail="Nie można przywrócić ogłoszenia, które ma już status COMPLETED."
        )

    if listing.status != "CANCELLED" or listing.is_active:
        raise HTTPException(
            status_code=400,
            detail=f"Można przywrócić tylko ogłoszenie anulowane (obecny status: {listing.status}, is_active: {listing.is_active})."
        )

    db.execute(
        text("""
            UPDATE listings
            SET status = 'ACTIVE', is_active = TRUE, updated_at = CURRENT_TIMESTAMP
            WHERE id_listing = :id
        """),
        {"id": id_listing}
    )
    db.commit()

    return {"message": f"Ogłoszenie {id_listing} zostało przywrócone (ACTIVE)."}

@app.post(
    "/listings/{id_listing}/offers/{id_offer}/reject",
    tags=["Oferty i użytkownicy"],
    responses={
        400: {"description": "Oferta jest już nieaktywna lub ogłoszenie nie ma statusu ACTIVE"},
        403: {"description": "Brak uprawnień (użytkownik nie jest autorem ogłoszenia)"},
        404: {"description": "Ogłoszenie lub oferta nie istnieje albo oferta nie należy do ogłoszenia"},
    }
)
def reject_offer(
    id_listing: int,
    id_offer: int,
    id_user: int = Query(..., gt=0, description="ID autora ogłoszenia odrzucającego ofertę"),
    db: Session = Depends(get_db)
):
    """
    Odrzuca konkretną ofertę pod ogłoszeniem (`is_active = FALSE`), pozostawiając ogłoszenie aktywne.
    Sprawdza autora ogłoszenia, powiązanie oferty z ogłoszeniem oraz statusy.
    """
    listing = db.execute(
        text("SELECT id_listing, id_user, status, is_active FROM listings WHERE id_listing = :id"),
        {"id": id_listing}
    ).first()

    if not listing or not listing.is_active:
        raise HTTPException(
            status_code=404,
            detail=f"Aktywne ogłoszenie o ID {id_listing} nie istnieje."
        )

    if listing.id_user != id_user:
        raise HTTPException(
            status_code=403,
            detail="Tylko autor ogłoszenia może odrzucać złożone pod nim oferty."
        )

    if listing.status != "ACTIVE":
        raise HTTPException(
            status_code=400,
            detail=f"Nie można odrzucić oferty, gdy ogłoszenie ma status {listing.status}."
        )

    offer = db.execute(
        text("SELECT id_offer, id_listing, is_active FROM offers WHERE id_offer = :id_offer"),
        {"id_offer": id_offer}
    ).first()

    if not offer or offer.id_listing != id_listing:
        raise HTTPException(
            status_code=404,
            detail=f"Oferta o ID {id_offer} nie istnieje w ogłoszeniu {id_listing}."
        )

    if not offer.is_active:
        raise HTTPException(
            status_code=400,
            detail=f"Oferta o ID {id_offer} jest już nieaktywna."
        )

    db.execute(
        text("""
            UPDATE offers
            SET is_active = FALSE, updated_at = CURRENT_TIMESTAMP
            WHERE id_offer = :id_offer AND id_listing = :id_listing
        """),
        {"id_offer": id_offer, "id_listing": id_listing}
    )
    db.commit()

    return {
        "message": f"Oferta {id_offer} pod ogłoszeniem {id_listing} została odrzucona.",
        "listing_status": listing.status
    }

@app.patch(
    "/users/{id_user}/profile",
    tags=["Oferty i użytkownicy"],
    responses={
        400: {"description": "Brak pól do aktualizacji lub zajęty nickname"},
        404: {"description": "Aktywny użytkownik lub profil nie istnieje"},
    }
)
def update_user_profile(
    id_user: int,
    payload: UserProfileUpdate,
    db: Session = Depends(get_db)
):
    """
    Aktualizuje wybrane pola profilu użytkownika (`nickname`, `discord_handle`, `city`, `bio`).
    Sprawdza aktywność użytkownika, unikalność pseudonimu oraz długości pól.
    """
    user = db.execute(
        text("SELECT id_user, is_active FROM users WHERE id_user = :id_user"),
        {"id_user": id_user}
    ).first()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=404,
            detail=f"Aktywny użytkownik o ID {id_user} nie istnieje."
        )

    profile = db.execute(
        text("SELECT id_user FROM user_profiles WHERE id_user = :id_user"),
        {"id_user": id_user}
    ).first()

    if not profile:
        raise HTTPException(
            status_code=404,
            detail=f"Profil dla użytkownika o ID {id_user} nie istnieje."
        )

    updates = []
    params = {"id_user": id_user}

    if payload.nickname is not None:
        cleaned_nickname = payload.nickname.strip()
        if not cleaned_nickname:
            raise HTTPException(status_code=400, detail="Pseudonim (nickname) nie może być pusty.")
        updates.append("nickname = :nickname")
        params["nickname"] = cleaned_nickname

    if payload.discord_handle is not None:
        cleaned_discord = payload.discord_handle.strip()
        updates.append("discord_handle = :discord_handle")
        params["discord_handle"] = cleaned_discord or None

    if payload.city is not None:
        cleaned_city = payload.city.strip()
        updates.append("city = :city")
        params["city"] = cleaned_city or None

    if payload.bio is not None:
        updates.append("bio = :bio")
        params["bio"] = payload.bio

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="Podaj co najmniej jedno pole do aktualizacji."
        )

    updates.append("updated_at = CURRENT_TIMESTAMP")

    try:
        sql = f"""
            UPDATE user_profiles
            SET {", ".join(updates)}
            WHERE id_user = :id_user
            RETURNING id_user, nickname, discord_handle, city, bio, updated_at
        """
        updated_row = db.execute(text(sql), params).mappings().first()
        db.commit()
        return {
            "message": "Profil użytkownika został zaktualizowany.",
            "profile": dict(updated_row)
        }
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Podany pseudonim (nickname) jest już zajęty przez innego użytkownika."
        )

@app.post(
    "/users/login",
    tags=["Oferty i użytkownicy"],
    responses={
        401: {"description": "Nieprawidłowy adres e-mail lub hasło"},
        403: {"description": "Konto użytkownika jest nieaktywne"},
    }
)
def login_user(payload: UserLogin, db: Session = Depends(get_db)):
    """
    Weryfikuje dane logowania użytkownika (`email` + hasło) i zwraca podstawowe dane konta oraz profilu (bez hasła).
    """
    normalized_email = payload.email.strip().lower()
    password_hash = hashlib.sha256(payload.password.encode()).hexdigest()

    user = db.execute(
        text("""
            SELECT u.id_user, u.email, u.password_hash, u.is_active,
                   up.nickname, up.discord_handle, up.city, up.bio
            FROM users u
            LEFT JOIN user_profiles up ON u.id_user = up.id_user
            WHERE LOWER(u.email) = :email
        """),
        {"email": normalized_email}
    ).mappings().first()

    if not user or user["password_hash"] != password_hash:
        raise HTTPException(
            status_code=401,
            detail="Nieprawidłowy adres e-mail lub hasło."
        )

    if not user["is_active"]:
        raise HTTPException(
            status_code=403,
            detail="Konto użytkownika jest nieaktywne."
        )

    return {
        "message": "Zalogowano pomyślnie.",
        "user": {
            "id_user": user["id_user"],
            "email": user["email"],
            "nickname": user["nickname"],
            "discord_handle": user["discord_handle"],
            "city": user["city"],
            "bio": user["bio"],
        }
    }

@app.get(
    "/users/{id_user}/offers",
    tags=["Oferty i użytkownicy"],
    responses={
        404: {"description": "Użytkownik nie istnieje lub jest nieaktywny"},
    }
)
def get_user_offers(
    id_user: int,
    only_active: bool = Query(default=False, description="Zwróć tylko aktywne oferty (is_active = TRUE)"),
    include_inactive_user: bool = Query(default=False, description="Czy uwzględnić nieaktywnego użytkownika"),
    db: Session = Depends(get_db)
):
    """
    Zwraca listę ofert złożonych przez wskazanego użytkownika wraz z podstawowymi informacjami o ogłoszeniu.
    """
    user = db.execute(
        text("SELECT id_user, is_active FROM users WHERE id_user = :id_user"),
        {"id_user": id_user}
    ).first()

    if not user or (not user.is_active and not include_inactive_user):
        raise HTTPException(
            status_code=404,
            detail=f"Użytkownik o ID {id_user} nie istnieje lub jest nieaktywny."
        )

    sql = """
        SELECT o.id_offer, o.id_listing, o.message, o.offered_price,
               o.is_active, o.created_at, o.updated_at,
               l.type AS listing_type, l.status AS listing_status, l.price AS listing_price,
               up.nickname AS listing_author_nickname
        FROM offers o
        JOIN listings l ON o.id_listing = l.id_listing
        JOIN user_profiles up ON l.id_user = up.id_user
        WHERE o.id_buyer = :id_user
    """
    params = {"id_user": id_user}

    if only_active:
        sql += " AND o.is_active = TRUE"

    sql += " ORDER BY o.created_at DESC, o.id_offer DESC"
    offers = list(db.execute(text(sql), params).mappings().all())

    return {
        "id_user": id_user,
        "count": len(offers),
        "offers": offers
    }