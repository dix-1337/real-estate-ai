"""Server-owned state and the complete read-only tool allowlist."""

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from real_estate_ai.modules.properties.public import Criteria, Feature


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Selection(StrictModel):
    criteria: Criteria = Field(default_factory=Criteria)
    prefer: list[Feature] = Field(default_factory=list)
    picks: list[UUID] = Field(default_factory=list)
    focus: UUID | None = None


class SearchProperties(Criteria):
    """Find active homes in Minsk. Supply only explicitly requested changes in BYN and m²."""

    prefer: list[Feature] = Field(default_factory=list, max_length=4)


class PropertyDetails(StrictModel):
    """Read verified facts of the focused listing, or a 1-based previous result."""

    position: int | None = Field(default=None, ge=1, le=5)


class LookupKnowledge(StrictModel):
    """Answer an agency, district or housing FAQ using the user's original question."""


class Clarify(StrictModel):
    """Ask for clarification, decline unsupported criteria or redirect an unrelated question."""

    reason: Literal[
        "goal", "unsupported", "unrelated", "ambiguous", "welcome", "private", "comparison"
    ]


class ComposeReply(StrictModel):
    """Write a Russian reply using {{fact}} substitutions. Empty if not supported."""

    text: str = Field(max_length=1000)


class CiteEvidence(ComposeReply):
    """Write the reply and identify the supporting sentences in order of use."""

    sentences: list[int] = Field(max_length=8)


type Tool = SearchProperties | PropertyDetails | LookupKnowledge | Clarify
TOOLS = (SearchProperties, PropertyDetails, LookupKnowledge, Clarify)


@dataclass
class Usage:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    missing: bool = False


class GatewayError(Exception):
    """Provider is unavailable or returned an invalid response."""
