"""Pydantic Models for Microsoft Teams Adaptive Cards."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AdaptiveCardElement(BaseModel):
    """Base class for all Adaptive Card elements."""

    model_config = ConfigDict(populate_by_name=True)

    type: str


class TextBlock(AdaptiveCardElement):
    """TextBlock element for Adaptive Cards."""

    type: Literal["TextBlock"] = "TextBlock"
    text: str
    weight: str | None = None
    wrap: bool | str | None = None
    spacing: str | None = None
    is_subtle: bool | str | None = Field(default=None, alias="isSubtle")


class Image(AdaptiveCardElement):
    """Image element for Adaptive Cards."""

    type: Literal["Image"] = "Image"
    url: str
    alt_text: str | None = Field(default=None, alias="altText")
    size: str | None = None
    style: str | None = None


class Column(AdaptiveCardElement):
    """Column element for Adaptive Cards."""

    type: Literal["Column"] = "Column"
    items: list[Any] = Field(default_factory=list)
    width: str | int | None = None


class ColumnSet(AdaptiveCardElement):
    """ColumnSet element for Adaptive Cards."""

    type: Literal["ColumnSet"] = "ColumnSet"
    columns: list[Column] = Field(default_factory=list)


class Fact(BaseModel):
    """Fact model component for FactSet."""

    title: str
    value: str


class FactSet(AdaptiveCardElement):
    """FactSet element for Adaptive Cards."""

    type: Literal["FactSet"] = "FactSet"
    facts: list[Fact] = Field(default_factory=list)


class TableCell(BaseModel):
    """TableCell element for Adaptive Cards."""

    type: Literal["TableCell"] = "TableCell"
    items: list[Any] = Field(default_factory=list)
    style: str | None = None


class TableRow(BaseModel):
    """TableRow element for Adaptive Cards."""

    type: Literal["TableRow"] = "TableRow"
    cells: list[TableCell] = Field(default_factory=list)


class TableColumnDef(BaseModel):
    """Table column definition."""

    width: int


class Table(AdaptiveCardElement):
    """Table element for Adaptive Cards."""

    type: Literal["Table"] = "Table"
    columns: list[TableColumnDef] = Field(default_factory=list)
    rows: list[TableRow] = Field(default_factory=list)


class ActionOpenUrl(BaseModel):
    """OpenUrl action for Adaptive Cards."""

    type: Literal["Action.OpenUrl"] = "Action.OpenUrl"
    title: str
    url: str


class MsTeamsMention(BaseModel):
    """Mention subset structure."""

    id: str
    name: str


class MentionEntity(BaseModel):
    """Mention Entity for Teams bindings."""

    type: Literal["mention"] = "mention"
    text: str
    mentioned: MsTeamsMention


class MsTeamsProps(BaseModel):
    """MsTeams specific properties in Adaptive Card."""

    width: str | None = None
    entities: list[MentionEntity] | None = None


class AdaptiveCard(BaseModel):
    """The root Adaptive Card payload."""

    type: Literal["AdaptiveCard"] = "AdaptiveCard"
    body: list[Any] = Field(default_factory=list)
    actions: list[ActionOpenUrl] | None = None
    msteams: MsTeamsProps | None = None
    schema_: str = Field(alias="$schema", default="https://adaptivecards.io/schemas/adaptive-card.json")
    version: str = "1.5"


class Attachment(BaseModel):
    """An attachment linking to an AdaptiveCard."""

    model_config = ConfigDict(populate_by_name=True)

    content_type: str = Field(default="application/vnd.microsoft.card.adaptive", alias="contentType")
    content_url: str | None = Field(default="null", alias="contentUrl")
    content: AdaptiveCard


class TeamsMessage(BaseModel):
    """Top-Level Webhook Request payload."""

    type: str = "message"
    attachments: list[Attachment] = Field(default_factory=list)
