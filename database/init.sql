-- 1. Użytkownicy (dane do logowania)
CREATE TABLE users (
    id_user SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- 2. Profile użytkowników (RELACJA 1:1 z tabelą users)
CREATE TABLE user_profiles (
    id_user INT PRIMARY KEY REFERENCES users(id_user) ON DELETE CASCADE,
    nickname VARCHAR(50) UNIQUE NOT NULL,
    discord_handle VARCHAR(50),
    city VARCHAR(100),
    bio TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- 3. Słownik zestawów kart
CREATE TABLE card_sets (
    id_set SERIAL PRIMARY KEY,
    set_code VARCHAR(20) UNIQUE NOT NULL,
    set_name VARCHAR(100) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- 4. Słownik stanów kart
CREATE TABLE conditions (
    id_condition SERIAL PRIMARY KEY,
    code VARCHAR(10) UNIQUE NOT NULL,
    description VARCHAR(255) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- 5. Katalog kart Pokémon
CREATE TABLE cards (
    id_card SERIAL PRIMARY KEY,
    id_set INT NOT NULL REFERENCES card_sets(id_set) ON DELETE RESTRICT,
    card_name VARCHAR(150) NOT NULL,
    rarity VARCHAR(50) NOT NULL,
    card_number VARCHAR(20) NOT NULL,
    image_url TEXT,
    is_active BOOLEAN DEFAULT TRUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- 6. Ogłoszenia (WTS, WTT, WTB)
CREATE TABLE listings (
    id_listing SERIAL PRIMARY KEY,
    id_user INT NOT NULL REFERENCES users(id_user) ON DELETE CASCADE,
    type VARCHAR(3) NOT NULL CHECK (type IN ('WTS', 'WTT', 'WTB')),
    price NUMERIC(10, 2) CHECK (price > 0),
    description TEXT,
    status VARCHAR(20) DEFAULT 'ACTIVE' NOT NULL CHECK (status IN ('ACTIVE', 'COMPLETED', 'CANCELLED')),
    is_active BOOLEAN DEFAULT TRUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- 7. Karty oferowane w ogłoszeniu (tabela pośrednia N:M)
CREATE TABLE listing_offered_cards (
    id_listing_offered SERIAL PRIMARY KEY,
    id_listing INT NOT NULL REFERENCES listings(id_listing) ON DELETE CASCADE,
    id_card INT NOT NULL REFERENCES cards(id_card) ON DELETE RESTRICT,
    id_condition INT NOT NULL REFERENCES conditions(id_condition) ON DELETE RESTRICT,
    quantity INT DEFAULT 1 NOT NULL CHECK (quantity > 0),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- 8. Karty poszukiwane w ogłoszeniu (tabela pośrednia N:M)
CREATE TABLE listing_wanted_cards (
    id_listing_wanted SERIAL PRIMARY KEY,
    id_listing INT NOT NULL REFERENCES listings(id_listing) ON DELETE CASCADE,
    id_card INT NOT NULL REFERENCES cards(id_card) ON DELETE RESTRICT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- 9. Oferty / wiadomości od kupujących
CREATE TABLE offers (
    id_offer SERIAL PRIMARY KEY,
    id_listing INT NOT NULL REFERENCES listings(id_listing) ON DELETE CASCADE,
    id_buyer INT NOT NULL REFERENCES users(id_user) ON DELETE CASCADE,
    message TEXT NOT NULL,
    offered_price NUMERIC(10, 2) CHECK (offered_price > 0),
    is_active BOOLEAN DEFAULT TRUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE OR REPLACE PROCEDURE accept_offer_and_close_listing(
    p_id_listing INT,
    p_id_offer INT
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE listings
    SET status = 'COMPLETED', updated_at = CURRENT_TIMESTAMP
    WHERE id_listing = p_id_listing AND status = 'ACTIVE';

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Transakcja przerwana: Ogłoszenie % nie istnieje lub nie jest aktywne.', p_id_listing;
    END IF;

    UPDATE offers
    SET is_active = TRUE, updated_at = CURRENT_TIMESTAMP
    WHERE id_offer = p_id_offer AND id_listing = p_id_listing;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Transakcja przerwana: Oferta % nie należy do ogłoszenia %.', p_id_offer, p_id_listing;
    END IF;

    UPDATE offers
    SET is_active = FALSE, updated_at = CURRENT_TIMESTAMP
    WHERE id_listing = p_id_listing AND id_offer != p_id_offer;
END;
$$;