-- ==========================================
-- DANE TESTOWE DLA PROJEKTU POKETRADE
-- ==========================================

-- 1. Użytkownicy
INSERT INTO users (email, password_hash) VALUES
('kacper.kowalski@example.com', 'hash_hasla_kacper_123'),
('anna.nowak@example.com', 'hash_hasla_anna_123'),
('michal.wisniewski@example.com', 'hash_hasla_michal_123'),
('julia.zielinska@example.com', 'hash_hasla_julia_123');

-- 2. Profile użytkowników (relacja 1:1 z users)
INSERT INTO user_profiles (id_user, nickname, discord_handle, city, bio) VALUES
(1, 'PokeKacper', 'kacper_tcg#1024', 'Wrocław', 'Zbieram głównie karty z serii Scarlet & Violet 151. Chętnie wymienię się na miejscu lub wysyłkowo.'),
(2, 'MistyWro', 'misty_cards', 'Wrocław', 'Kolekcjonerka kart wodnych i psychicznych. Interesują mnie tylko karty w stanie NM.'),
(3, 'CharizardHunter', 'hunter_pl#9988', 'Kraków', 'Sprzedaję powtórki z otwierania boosterów oraz poluję na rzadkie karty EX.'),
(4, 'EeveeFan', 'julia_eevee', 'Warszawa', 'Szukam wszystkich ewolucji Eevee do mojego segregatora!');

-- 3. Słownik zestawów kart
INSERT INTO card_sets (set_code, set_name) VALUES
('MEW', 'Scarlet & Violet—151'),
('SVI', 'Scarlet & Violet Base Set'),
('OBF', 'Obsidian Flames'),
('PAL', 'Paldea Evolved');

-- 4. Słownik stanów kart
INSERT INTO conditions (code, description) VALUES
('NM', 'Near Mint — stan niemal idealny, brak widocznych rys i otarć'),
('LP', 'Lightly Played — lekkie ślady użytkowania na krawędziach'),
('MP', 'Moderately Played — wyraźniejsze ślady gry, drobne zagięcia'),
('HP', 'Heavily Played — mocno zużyta karta, widoczne uszkodzenia');

-- 5. Katalog kart Pokémon
INSERT INTO cards (id_set, card_name, rarity, card_number, image_url) VALUES
(1, 'Charizard ex', 'Special Illustration Rare', '199/165', 'https://images.pokemontcg.io/sv3pt5/199.png'),
(1, 'Mew ex', 'Ultra Rare', '151/165', 'https://images.pokemontcg.io/sv3pt5/151.png'),
(1, 'Pikachu', 'Illustration Rare', '173/165', 'https://images.pokemontcg.io/sv3pt5/173.png'),
(2, 'Gardevoir ex', 'Special Illustration Rare', '245/198', 'https://images.pokemontcg.io/sv1/245.png'),
(2, 'Miraidon ex', 'Special Illustration Rare', '244/198', 'https://images.pokemontcg.io/sv1/244.png'),
(3, 'Charmander', 'Promo / Rare', '044/197', 'https://images.pokemontcg.io/sv3/44.png');

-- 6. Ogłoszenia (WTS = sprzedaż, WTT = wymiana, WTB = kupię)
INSERT INTO listings (id_user, type, price, description, status) VALUES
(1, 'WTT', NULL, 'Wymienię mojego powtórkowego Mew ex (151) na Pikachu Illustration Rare z tego samego setu.', 'ACTIVE'),
(3, 'WTS', 480.00, 'Sprzedam Charizard ex SIR z setu 151. Karta prosto z paczki w koszulce i toploaderze.', 'ACTIVE'),
(2, 'WTB', 140.00, 'Kupię Gardevoir ex SIR w stanie Near Mint. Najlepiej odbiór osobisty we Wrocławiu.', 'ACTIVE'),
(4, 'WTS', 65.00, 'Sprzedam Miraidon ex w stanie LP — minimalny whitening na tyle karty.', 'COMPLETED');

-- 7. Karty oferowane w ogłoszeniach (dla WTT i WTS)
INSERT INTO listing_offered_cards (id_listing, id_card, id_condition, quantity) VALUES
(1, 2, 1, 1), -- Ogłoszenie 1 (WTT): Kacper oferuje 1x Mew ex (NM)
(2, 1, 1, 1), -- Ogłoszenie 2 (WTS): Michał sprzedaje 1x Charizard ex (NM)
(4, 5, 2, 1); -- Ogłoszenie 4 (WTS): Julia sprzedawała 1x Miraidon ex (LP)

-- 8. Karty poszukiwane w ogłoszeniach (dla WTT i WTB)
INSERT INTO listing_wanted_cards (id_listing, id_card) VALUES
(1, 3), -- Ogłoszenie 1 (WTT): Kacper szuka Pikachu IR
(3, 4); -- Ogłoszenie 3 (WTB): Anna szuka Gardevoir ex SIR

-- 9. Oferty / wiadomości od innych użytkowników
INSERT INTO offers (id_listing, id_buyer, message, offered_price) VALUES
(1, 2, 'Cześć! Mam Pikachu 173/165 w stanie NM, możemy wymienić się we Wrocławiu w weekend?', NULL),
(2, 1, 'Czy zejdziesz z ceny do 450 zł przy szybkim przelewie?', 450.00),
(2, 4, 'Biorę za pełną kwotę 480 zł z wysyłką InPost!', 480.00);