"""Teams messaging service."""

from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin

import httpx
from ldap3.core.exceptions import LDAPException

from app.logic.config import config
from app.logic.models.teams_card import (
    ActionOpenUrl,
    AdaptiveCard,
    Attachment,
    Column,
    ColumnSet,
    Fact,
    FactSet,
    Image,
    MentionEntity,
    MsTeamsMention,
    MsTeamsProps,
    Table,
    TableCell,
    TableColumnDef,
    TableRow,
    TeamsMessage,
    TextBlock,
)
from app.logic.services.ldap import LdapService
from app.logic.utils.logger import ProgressLogger


@dataclass
class TeamsMessageContext:
    """Context parameters for creating a Teams message."""

    card_data: dict
    tickets_by_assignee_rows: list[TableRow]
    entities: list[MentionEntity]
    tagged_people_text_block: str
    reply_to_message_id: str
    execution_id: str | None = None


class TeamsService:
    """Service to handle interactions with MS Teams via PowerAutomate."""

    def __init__(self, ldap_service: LdapService, logger: ProgressLogger) -> None:
        """Initialize the TeamsService.

        Args:
            ldap_service: Directory service for looking up users.
            logger: Tool for logging actions.
        """
        self.ldap_service = ldap_service
        self.logger = logger

    def tickets_list_to_formatted_string(self, ticket_ids: list[str], *, with_link: bool = False) -> str:  # noqa: PLR6301
        """Format a list of tickets into a string.

        Returns:
            The formatted string.
        """
        return (
            ", ".join(
                [
                    f"[{ticket_id}]({urljoin(config.services.jira.base_url, f'browse/{ticket_id}')})"
                    if with_link
                    else f"{ticket_id}"
                    for ticket_id in ticket_ids
                ],
            )
            if ticket_ids
            else ""
        )

    def create_table_row(self, assignee: Any, assignee_data: dict[str, Any]) -> TableRow:
        """Create a table row for the assignee data.

        Args:
            assignee: The assignee object.
            assignee_data: The data for the assignee.

        Returns:
            The TableRow object.
        """
        return TableRow(
            cells=[
                TableCell(
                    items=[TextBlock(text=assignee.displayName, wrap="true")],
                    style="accent",
                ),
                TableCell(
                    items=[
                        TextBlock(
                            text=self.tickets_list_to_formatted_string(assignee_data["missing_psrv"]), wrap="true"
                        )
                    ],
                    style="accent",
                ),
                TableCell(
                    items=[
                        TextBlock(
                            text=self.tickets_list_to_formatted_string(
                                list(set(assignee_data["missing_jira"] + assignee_data["invalid_fix_versions"]))
                            ),
                            wrap="true",
                        )
                    ],
                    style="accent",
                ),
                TableCell(
                    items=[
                        TextBlock(
                            text=self.tickets_list_to_formatted_string(assignee_data["disabled_change_requests"]),
                            wrap="true",
                        )
                    ],
                    style="accent",
                ),
                TableCell(
                    items=[
                        TextBlock(
                            text=self.tickets_list_to_formatted_string(assignee_data["invalid_h3_packages"]),
                            wrap="true",
                        )
                    ],
                    style="accent",
                ),
                TableCell(
                    items=[
                        TextBlock(text=self.tickets_list_to_formatted_string(assignee_data["unready"]), wrap="true")
                    ],
                    style="accent",
                ),
            ]
        )

    def entity_already_exists(self, entities: list[MentionEntity], new_entity: MentionEntity) -> bool:  # noqa: PLR6301
        """Check if an entity with the same mentioned ID already exists in the list.

        Args:
            entities: Existing entities list.
            new_entity: New entity to check.

        Returns:
            True if it exists, False otherwise.
        """
        return any(entity.mentioned.id == new_entity.mentioned.id for entity in entities)

    def create_mention_entity(self, display_name: str, upn: str) -> MentionEntity:  # noqa: PLR6301
        """Create a mention entity for Teams messaging.

        Args:
            display_name: The display name.
            upn: The user principal name.

        Returns:
            The MentionEntity object.
        """
        return MentionEntity(
            text=f"<at>{display_name}</at>",
            mentioned=MsTeamsMention(
                id=upn,
                name=display_name,
            ),
        )

    def add_entity_to_tagged_people(
        self,
        entity: MentionEntity,
        entities: list[MentionEntity],
        tagged_people_text_block: str,
    ) -> str:
        """Add entity to the tagged people list if it doesn't already exist.

        Args:
            entity: The entity to add.
            entities: The list of entities.
            tagged_people_text_block: The text block containing tags.

        Returns:
            The updated tagged people text block.
        """
        if not self.entity_already_exists(entities, entity):
            if tagged_people_text_block:
                tagged_people_text_block += ", "

            entities.append(entity)
            tagged_people_text_block += f"{entity.text}"

        return tagged_people_text_block

    def add_display_name_to_tagged_people(self, display_name: str, tagged_people_text_block: str) -> str:  # noqa: PLR6301
        """Add display name to tagged people text block if not already present.

        Args:
            display_name: The display name.
            tagged_people_text_block: The text block.

        Returns:
            The updated tagged people text block.
        """
        if display_name not in tagged_people_text_block:
            if tagged_people_text_block:
                tagged_people_text_block += ", "
            tagged_people_text_block += display_name
        return tagged_people_text_block

    def get_upn_from_email(self, email_address: str) -> str | None:
        """Get the User Principal Name from Active Directory via email.

        Args:
            email_address: The email to search.

        Returns:
            The UPN if found, else None.
        """
        upn = None

        search_result = self.ldap_service.get_users_by_email(email_address)
        first_user = search_result[0] if search_result else None

        if first_user:
            upn = first_user["userPrincipalName"]

        return upn

    def process_ticket_reviewer(
        self,
        reviewer: Any,
        entities: list[MentionEntity],
        tagged_people_text_block: str,
    ) -> str:
        """Process QC assignee or code reviewer for a ticket.

        Args:
            reviewer: The reviewer object.
            entities: The current mention entities.
            tagged_people_text_block: The text block.

        Returns:
            The updated tagged people text block.
        """
        if not reviewer:
            return tagged_people_text_block

        try:
            reviewer_upn = self.get_upn_from_email(reviewer.emailAddress)
            if reviewer_upn:
                entity = self.create_mention_entity(reviewer.displayName, reviewer_upn)
                tagged_people_text_block = self.add_entity_to_tagged_people(entity, entities, tagged_people_text_block)
            else:
                self.logger.log(f"No user was found on the AD for email {reviewer.emailAddress}.")
                tagged_people_text_block = self.add_display_name_to_tagged_people(
                    reviewer.displayName,
                    tagged_people_text_block,
                )

        except LDAPException:
            # We assume the caller handles or ignores the specific LDAP exception logging if needed,
            # or we log it here. The original code logged "Unable to get UPN from AD."
            self.logger.log("Unable to get UPN from AD.")

        return tagged_people_text_block

    def create_message(  # noqa: PLR6301
        self,
        context: TeamsMessageContext,
    ) -> TeamsMessage:
        """Create the Teams message using strict Pydantic modeling.

        Args:
            context: Message generation context.

        Returns:
            The validated TeamsMessage object structure.
        """
        release_name_text = f"{context.card_data['project']['name']} - {context.card_data['release']['name']}"

        if context.card_data["release"]["startDateUtc"]:
            start_date_text = f"Created {context.card_data['release']['startDateUtc']:%Y/%m/%d}"
        else:
            start_date_text = "No start date"

        # Construct Main Card
        main_actions = [
            ActionOpenUrl(title="View Jira release", url=context.card_data["release"]["url"]),
        ]

        if config.services.dashboard.url:
            main_actions.append(
                ActionOpenUrl(title="Open dashboard", url=config.services.dashboard.url),
            )

        if config.services.dashboard.help_url:
            main_actions.append(
                ActionOpenUrl(title="Help", url=config.services.dashboard.help_url),
            )

        if context.execution_id and config.services.dashboard.url:
            main_actions.append(
                ActionOpenUrl(
                    title="View Full Report",
                    url=f"{config.services.dashboard.url}/?tab=history&id={context.execution_id}",
                )
            )

        extracted_facts = [Fact(title=f["title"], value=f["value"]) for f in context.card_data["properties"]]

        main_card = AdaptiveCard(
            body=[
                ColumnSet(
                    columns=[
                        Column(
                            width="auto",
                            items=[
                                Image(
                                    url=f"{context.card_data['project']['avatar']}",
                                    alt_text=release_name_text,
                                    size="Small",
                                    style="Person",
                                )
                            ],
                        ),
                        Column(
                            width="stretch",
                            items=[
                                TextBlock(text=release_name_text, weight="Bolder", wrap="true"),
                                TextBlock(text=start_date_text, spacing="None", isSubtle="true", wrap="true"),
                            ],
                        ),
                    ]
                ),
                TextBlock(text=f"{context.card_data['description']}", wrap="true"),
                FactSet(facts=extracted_facts),
                TextBlock(text=context.tagged_people_text_block, wrap="true"),
            ],
            actions=main_actions,
            msteams=MsTeamsProps(width="Full", entities=context.entities),
        )

        # Construct Table Card
        table_card = AdaptiveCard(
            body=[
                TextBlock(text=release_name_text, wrap="true"),
                Table(
                    columns=[TableColumnDef(width=1) for _ in range(6)],
                    rows=context.tickets_by_assignee_rows,
                ),
            ],
            msteams=MsTeamsProps(width="Full"),
        )

        # Construct Reply Reference Card
        reply_card = AdaptiveCard(body=[TextBlock(text=f"{context.reply_to_message_id}", wrap="true")])

        return TeamsMessage(
            attachments=[
                Attachment(content=main_card),
                Attachment(content=table_card),
                Attachment(content=reply_card),
            ]
        )

    async def send_message(self, message: TeamsMessage) -> None:
        """Send the message to out MS Teams via HTTP webhook asynchronously."""
        self.logger.log("Sending the message on the Teams channel... ", nl=False)

        # We configure a custom transport with retries for httpx
        transport = httpx.AsyncHTTPTransport(retries=5)

        async with httpx.AsyncClient(transport=transport, timeout=10.0) as client:
            payload = message.model_dump(by_alias=True, exclude_none=True)

            r = await client.post(
                url=f"{config.services.teams.workflow.host}/"
                f"powerautomate/automations/direct/workflows/"
                f"{config.services.teams.workflow.id}/"
                f"triggers/manual/paths/invoke",
                json=payload,
                params={
                    "api-version": config.services.teams.workflow.api_version,
                    "sp": "/triggers/manual/run",
                    "sv": "1.0",
                    "sig": config.services.teams.workflow.signature,
                },
            )

            r.raise_for_status()

        self.logger.log("Done!")
