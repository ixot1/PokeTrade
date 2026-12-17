# PokeTrade

[🇵🇱 Wersja polska](#-wersja-polska) | [🇬🇧 English version](#-english-version)

---

## 🇵🇱 Wersja polska

Backend do systemu wymiany kart TCG (Trading Card Game), zbudowany w oparciu o FastAPI i relacyjną bazę danych PostgreSQL uruchamianą w Dockerze.

### Technologie

* **Python 3**
* **FastAPI** – framework do budowy REST API i dokumentacji Swagger UI
* **SQLAlchemy** – warstwa połączenia i zapytań do bazy danych
* **PostgreSQL 16** – relacyjna baza danych (uruchamiana w kontenerze Docker)
* **psycopg** – sterownik PostgreSQL dla Pythona
* **python-dotenv** – wczytywanie konfiguracji ze zmiennych środowiskowych (`.env`)
* **Docker & Docker Compose** – konteneryzacja bazy danych

### Struktura projektu

* `main.py` – główny plik aplikacji FastAPI z endpointami
* `schemas.py` – modele Pydantic definiujące schematy i walidację danych wejściowych/wyjściowych API
* `database.py` – konfiguracja połączenia z bazą danych
* `docker-compose.yml` – definicja kontenera PostgreSQL
* `database/init.sql` – skrypt tworzący schemat bazy danych (tabele, relacje, procedury)
* `database/seed.sql` – przykładowe dane testowe
* `.env.example` – szablon pliku konfiguracyjnego
* `requirements.txt` – lista wymaganych bibliotek Pythona

### Jak uruchomić projekt

#### 1. Sklonuj repozytorium

```bash
git clone <adres-repozytorium>
cd PokeTrade
```

#### 2. Skonfiguruj zmienne środowiskowe

Skopiuj plik `.env.example` jako `.env` i uzupełnij własne wartości (m.in. `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `DATABASE_URL`):

```bash
cp .env.example .env
```

*(W Windows PowerShell możesz użyć: `Copy-Item .env.example .env`)*

#### 3. Uruchom bazę danych (Docker)

```bash
docker compose up -d
```

Przy pierwszym uruchomieniu automatycznie wykona się skrypt `database/init.sql`.

#### 4. Załaduj dane testowe (opcjonalnie)

Aby wypełnić bazę przykładowymi danymi do testów, wykonaj skrypt `database/seed.sql` (podmień `<POSTGRES_USER>` i `<POSTGRES_DB>` na wartości z Twojego pliku `.env`):

```bash
docker exec -i poketrade_db psql -U <POSTGRES_USER> -d <POSTGRES_DB> < database/seed.sql
```

*(W Windows PowerShell: `Get-Content database/seed.sql | docker exec -i poketrade_db psql -U <POSTGRES_USER> -d <POSTGRES_DB>`)*

> **Uwaga:** Skrypt `database/seed.sql` jest przeznaczony do uruchamiania na świeżej lub wcześniej wyczyszczonej bazie danych — ponowne uruchomienie na już wypełnionych tabelach może spowodować błędy naruszenia ograniczeń unikalności (`UNIQUE`).

#### 5. Utwórz środowisko wirtualne i zainstaluj zależności

```bash
python -m venv .venv
```

Aktywuj środowisko:

* **Windows (PowerShell):** `.venv\Scripts\Activate.ps1`
* **Linux / macOS:** `source .venv/bin/activate`

Zainstaluj biblioteki:

```bash
pip install -r requirements.txt
```

#### 6. Uruchom serwer FastAPI

```bash
fastapi dev main.py
```

Po uruchomieniu API będzie dostępne pod adresem `http://127.0.0.1:8000`, a interaktywna dokumentacja Swagger UI pod adresem:

* `http://127.0.0.1:8000/docs`

---

## 🇬🇧 English version

A TCG (Trading Card Game) trading backend built with FastAPI and a PostgreSQL relational database running in Docker.

### Tech Stack

* **Python 3**
* **FastAPI** – framework for building REST APIs and Swagger UI documentation
* **SQLAlchemy** – database connection and query layer
* **PostgreSQL 16** – relational database (running in a Docker container)
* **psycopg** – PostgreSQL adapter for Python
* **python-dotenv** – loading configuration from environment variables (`.env`)
* **Docker & Docker Compose** – database containerization

### Project Structure

* `main.py` – main FastAPI application file with endpoints
* `schemas.py` – Pydantic models defining API request/response schemas and validation
* `database.py` – database connection configuration (requires `DATABASE_URL` in `.env`)
* `docker-compose.yml` – PostgreSQL container definition
* `database/init.sql` – script creating the database schema (tables, relations, stored procedures)
* `database/seed.sql` – sample test data
* `.env.example` – environment variables template
* `requirements.txt` – list of required Python packages

### How to Run

#### 1. Clone the repository

```bash
git clone <repository-url>
cd PokeTrade
```

#### 2. Configure environment variables

Copy `.env.example` to `.env` and fill in your own values (`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `DATABASE_URL`):

```bash
cp .env.example .env
```

*(On Windows PowerShell: `Copy-Item .env.example .env`)*

#### 3. Start the database (Docker)

```bash
docker compose up -d
```

On the first run, `database/init.sql` will be executed automatically.

#### 4. Load test data (optional)

To populate the database with sample test data, run `database/seed.sql` (replace `<POSTGRES_USER>` and `<POSTGRES_DB>` with the values from your `.env` file):

```bash
docker exec -i poketrade_db psql -U <POSTGRES_USER> -d <POSTGRES_DB> < database/seed.sql
```

*(On Windows PowerShell: `Get-Content database/seed.sql | docker exec -i poketrade_db psql -U <POSTGRES_USER> -d <POSTGRES_DB>`)*

> **Note:** `database/seed.sql` is intended to be run on a fresh or cleared database — running it again on already populated tables may cause `UNIQUE` constraint violations.

#### 5. Create a virtual environment and install dependencies

```bash
python -m venv .venv
```

Activate the environment:

* **Windows (PowerShell):** `.venv\Scripts\Activate.ps1`
* **Linux / macOS:** `source .venv/bin/activate`

Install packages:

```bash
pip install -r requirements.txt
```

#### 6. Run the FastAPI server

```bash
fastapi dev main.py
```

Once running, the API will be available at `http://127.0.0.1:8000`, and the interactive Swagger UI documentation at:

* `http://127.0.0.1:8000/docs`