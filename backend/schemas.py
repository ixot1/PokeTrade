from pydantic import BaseModel, Field, model_validator, EmailStr, field_validator
from typing import Optional, List, Literal
from decimal import Decimal

class UserLogin(BaseModel):
    email: str = Field(..., min_length=3, max_length=255, description="Np. example@example.com")
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Podaj prosty poprawny adres e-mail, np. example@example.com.")
        return cleaned

    model_config = {
        "json_schema_extra": {
            "example": {
                "email": "example@example.com",
                "password": "password123"
            }
        }
    }

class UserProfileUpdate(BaseModel):
    nickname: Optional[str] = Field(default=None, min_length=1, max_length=50)
    discord_handle: Optional[str] = Field(default=None, max_length=50)
    city: Optional[str] = Field(default=None, max_length=100)
    bio: Optional[str] = Field(default=None)

class OfferedCardInput(BaseModel):
    id_card: int = Field(..., gt=0, description="ID karty z katalogu")
    id_condition: int = Field(..., gt=0, description="ID stanu karty (np. 1 = NM)")
    quantity: int = Field(default=1, gt=0, le=100, description="Liczba sztuk (minimum 1)")


class ListingCreate(BaseModel):
    id_user: int = Field(..., gt=0, description="ID użytkownika wystawiającego ogłoszenie")
    type: Literal["WTS", "WTT", "WTB"] = Field(..., description="Typ ogłoszenia: WTS, WTT lub WTB")
    price: Optional[Decimal] = Field(default=None, gt=0, description="Cena w PLN (wymagana dla WTS, zabroniona dla WTT)")
    description: Optional[str] = Field(default=None, max_length=1000, description="Opis ogłoszenia")
    offered_cards: List[OfferedCardInput] = Field(default_factory=list, description="Karty oferowane (dla WTS i WTT)")
    wanted_card_ids: List[int] = Field(default_factory=list, description="Lista ID kart poszukiwanych (dla WTT i WTB)")

    @model_validator(mode="after")
    def validate_business_rules(self):
        if self.type == "WTS":
            if self.price is None:
                raise ValueError("Ogłoszenie sprzedaży (WTS) musi posiadać cenę większą od 0.")
            if not self.offered_cards:
                raise ValueError("Ogłoszenie sprzedaży (WTS) musi zawierać co najmniej jedną oferowaną kartę.")
        elif self.type == "WTT":
            if self.price is not None:
                raise ValueError("Ogłoszenie wymiany (WTT) nie może mieć ustawionej ceny.")
            if not self.offered_cards or not self.wanted_card_ids:
                raise ValueError("Ogłoszenie wymiany (WTT) wymaga podania zarówno kart oferowanych, jak i poszukiwanych.")
        elif self.type == "WTB":
            if not self.wanted_card_ids:
                raise ValueError("Ogłoszenie kupna (WTB) musi wskazywać co najmniej jedną poszukiwaną kartę.")
        return self

    model_config = {
        "json_schema_extra": {
            "example": {
                "id_user": 1,
                "type": "WTS",
                "price": 450.00,
                "description": "Charizard ex SIR prosto z boostera, stan NM",
                "offered_cards": [
                    {"id_card": 1, "id_condition": 1, "quantity": 1}
                ],
                "wanted_card_ids": []
            }
        }
    }


class OfferCreate(BaseModel):
    id_buyer: int = Field(..., gt=0, description="ID użytkownika składającego ofertę")
    message: str = Field(..., min_length=3, max_length=1000, description="Treść wiadomości / propozycji")
    offered_price: Optional[Decimal] = Field(default=None, gt=0, description="Opcjonalna proponowana kwota w PLN")

    model_config = {
        "json_schema_extra": {
            "example": {
                "id_buyer": 2,
                "message": "Cześć! Czy możliwy jest odbiór osobisty we Wrocławiu za 440 zł?",
                "offered_price": 440.00
            }
        }
    }


class UserCreate(BaseModel):
    email: str = Field(..., min_length=3, max_length=255, description="Adres e-mail użytkownika")
    password: str = Field(..., min_length=4, max_length=100, description="Hasło (min. 4 znaki)")
    nickname: str = Field(..., min_length=3, max_length=50, description="Unikalny pseudonim w serwisie")
    discord_handle: Optional[str] = Field(default=None, max_length=50)
    city: Optional[str] = Field(default=None, max_length=100)
    bio: Optional[str] = Field(default=None, max_length=500)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Podaj poprawny adres e-mail, np. example@example.com.")
        return cleaned

    model_config = {
        "json_schema_extra": {
            "example": {
                "email": "example@example.com",
                "password": "password123",
                "nickname": "AshKetchum",
                "discord_handle": "ash#1234",
                "city": "Wrocław",
                "bio": "Kolekcjonuję karty z serii 151."
            }
        }
    }