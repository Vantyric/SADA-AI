"""Validated operator attestations. References resolve in the operator's offline records."""

import re
import unicodedata
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Category = Literal["general", "family", "transport", "health", "services", "education"]
Code = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{2,47}$")]
Reference = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{2,63}$")]
ClipID = Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]
Label = Annotated[str, Field(min_length=1, max_length=64)]
Phrase = Annotated[str, Field(min_length=1, max_length=400)]


def visible(value):
    return not any(unicodedata.category(c).startswith("C") for c in value)


def key(text):
    """Keep questions, punctuation within phrases, identifiers, and every word."""
    plain = unicodedata.normalize("NFC", text).replace("؟", "?")
    glyphs = "".join(
        str(int(c)) if c.isdecimal() else c for c in plain if c != "ـ" and not "\u064b" <= c <= "\u0652"
    )
    return re.sub(r" +", " ", glyphs).strip(" ").rstrip(".!۔ ")


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Alias(Record):
    text: Phrase
    context: Category | None = None

    @field_validator("text")
    @classmethod
    def phrase_visible(cls, text):
        if not visible(text) or not key(text):
            raise ValueError("Expected one visible phrase")
        return text


class Rights(Record):
    signer_ref: Reference
    consent_ref: Reference
    rights_ref: Reference
    local_playback: Literal[True]
    download: bool = False
    expires: date | None = None


class Entry(Record):
    phrase_id: Code
    language: Literal["iraqi-sign"]
    kind: Literal["human-video"]
    meaning: Phrase
    variant: Code
    label: Label
    category: Category
    aliases: list[Alias] = Field(default_factory=list, max_length=30)
    rights: Rights

    @field_validator("meaning", "label")
    @classmethod
    def text_visible(cls, text):
        return Alias.phrase_visible(text)

    @model_validator(mode="after")
    def unique_aliases(self):
        pairs = [(key(a.text), a.context) for a in self.aliases]
        if len(pairs) != len(set(pairs)):
            raise ValueError("Duplicate aliases")
        return self


class Translate(Record):
    text: Phrase
    confirmed: bool
    source: Literal["typed", "speech"] = "typed"
    context: Category | None = None
