from typing import Protocol, Any, List
import requests
from requests.adapters import HTTPAdapter, Retry
from urllib.parse import urljoin

from ldap3.core.exceptions import LDAPException
from app.logic.config import config
from app.logic.services.ldap import LdapService
from app.logic.utils.logger import ProgressLogger

class TeamsService:
    def __init__(self, ldap_service: LdapService, logger: ProgressLogger):
        self.ldap_service = ldap_service
        self.logger = logger
    
    def tickets_list_to_formatted_string(self, ticket_ids: List[str], *, with_link: bool = False) -> str:

        return ", ".join(
            [
                f"[{ticket_id}]({urljoin(config.services.jira.base_url, f'browse/{ticket_id}')})" if with_link
                else f"{ticket_id}"
                for ticket_id in ticket_ids
            ],
        ) if ticket_ids else ""

    def create_table_row(self, assignee, assignee_data) -> dict:
        """Create a table row for the assignee data."""
        return {
            "type": "TableRow",
            "cells": [
                {
                    "type": "TableCell",
                    "items": [{
                        "type": "TextBlock",
                        "text": assignee.displayName, "wrap": "true",
                    }],
                    "style": "accent",
                },
                {
                    "type": "TableCell",
                    "items": [{
                        "type": "TextBlock",
                        "text": self.tickets_list_to_formatted_string(assignee_data["missing_psrv"]),

                        "wrap": "true",
                    }],
                    "style": "accent",
                },
                {
                    "type": "TableCell",
                    "items": [{
                        "type": "TextBlock",
                        "text": self.tickets_list_to_formatted_string(list(set(
                            assignee_data["missing_jira"] + assignee_data["invalid_fix_versions"],

                        ))),
                        "wrap": "true",
                    }],
                    "style": "accent",
                },
                {
                    "type": "TableCell",
                    "items": [{
                        "type": "TextBlock",
                        "text": self.tickets_list_to_formatted_string(assignee_data["disabled_change_requests"]),

                        "wrap": "true",
                    }],
                    "style": "accent",
                },
                {
                    "type": "TableCell",
                    "items": [{
                        "type": "TextBlock",
                        "text": self.tickets_list_to_formatted_string(assignee_data["invalid_h3_packages"]),

                        "wrap": "true",
                    }],
                    "style": "accent",
                },
                {
                    "type": "TableCell",
                    "items": [{
                        "type": "TextBlock",
                        "text": self.tickets_list_to_formatted_string(assignee_data["unready"]),

                        "wrap": "true",
                    }],
                    "style": "accent",
                },
            ],
        }


    def entity_already_exists(self, entities, new_entity):

        """Check if an entity with the same mentioned ID already exists in the list."""
        return any(
            entity.get("mentioned", {}).get("id") == new_entity.get("mentioned", {}).get("id")
            for entity in entities
        )

    def create_mention_entity(self, display_name: str, upn: str) -> dict:

        """Create a mention entity for Teams messaging."""
        return {
            "type": "mention",
            "text": f"<at>{display_name}</at>",
            "mentioned": {
                "id": upn,
                "name": display_name,
            },
        }

    def add_entity_to_tagged_people(self, entity: dict, entities: list, tagged_people_text_block: str) -> str:
        """Add entity to the tagged people list if it doesn't already exist."""
        if not self.entity_already_exists(entities, entity):

            if tagged_people_text_block:
                tagged_people_text_block += ", "

            entities.append(entity)
            tagged_people_text_block += f"{entity['text']}"

        return tagged_people_text_block

    def add_display_name_to_tagged_people(self, display_name: str, tagged_people_text_block: str) -> str:

        """Add display name to tagged people text block if not already present."""
        if display_name not in tagged_people_text_block:
            if tagged_people_text_block:
                tagged_people_text_block += ", "
            tagged_people_text_block += display_name
        return tagged_people_text_block

    def get_upn_from_email(self, email_address):

        upn = None

        search_result = self.ldap_service.get_users_by_email(email_address)
        first_user = search_result[0] if search_result else None

        if first_user:
            upn = first_user["userPrincipalName"]

        return upn

    def process_ticket_reviewer(self, reviewer, entities: list, tagged_people_text_block: str) -> str:
        """Process QC assignee or code reviewer for a ticket."""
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
                    reviewer.displayName, tagged_people_text_block,
                )

        except LDAPException:
            # We assume the caller handles or ignores the specific LDAP exception logging if needed,
            # or we log it here. The original code logged "Unable to get UPN from AD."
            self.logger.log("Unable to get UPN from AD.")

        return tagged_people_text_block

    def create_message(self, card_data: dict, tickets_by_assignee_rows: list, entities: list, tagged_people_text_block: str, reply_to_message_id: str, execution_id: str = None) -> dict:
        """Create the Teams message dictionary."""
        return {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "contentUrl": "null",
                    "content": {
                        "type": "AdaptiveCard",
                        "body": [
                            {
                                "type": "ColumnSet",
                                "columns": [
                                    {
                                        "type": "Column",
                                        "items": [
                                            {
                                                "type": "Image",
                                                "style": "Person",
                                                "url": f"{card_data['project']['avatar']}",
                                                "altText": f"{card_data['project']['name']} - "
                                                           f"{card_data['release']['name']}",
                                                "size": "Small",
                                            },
                                        ],
                                        "width": "auto",
                                    },
                                    {
                                        "type": "Column",
                                        "items": [
                                            {
                                                "type": "TextBlock",
                                                "weight": "Bolder",
                                                "text": f"{card_data['project']['name']} - {card_data['release']['name']}",
                                                "wrap": "true",
                                            },
                                            {
                                                "type": "TextBlock",
                                                "spacing": "None",
                                                "text": f"Created {card_data['release']['startDateUtc']:%Y/%m/%d}"
                                                if card_data["release"]["startDateUtc"] else "No start date",
                                                "isSubtle": "true",
                                                "wrap": "true",
                                            },
                                        ],
                                        "width": "stretch",
                                    },
                                ],
                            },
                            {
                                "type": "TextBlock",
                                "text": f"{card_data['description']}",
                                "wrap": "true",
                            },
                            {
                                "type": "FactSet",
                                "facts": card_data["properties"],
                            },
                            {
                                "type": "TextBlock",
                                "text": tagged_people_text_block,
                                "wrap": "true",
                            },
                        ],
                        "actions": [
                            {
                                "type": "Action.OpenUrl",
                                "title": "View Jira release",
                                "url": card_data["release"]["url"],
                            },
                            {
                                "type": "Action.OpenUrl",
                                "title": "Open dashboard",
                                "url": config.services.dashboard.url,
                            },
                            {
                                "type": "Action.OpenUrl",
                                "title": "Help",
                                "url": config.services.dashboard.help_url,
                            },
                        ] + ([{
                            "type": "Action.OpenUrl",
                            "title": "View Full Report",
                            "url": f"{config.services.dashboard.url}/?tab=history&id={execution_id}",
                        }] if execution_id else []),
                        "msteams": {
                            "width": "Full",
                            "entities": entities,
                        },
                        "$schema": "https://adaptivecards.io/schemas/adaptive-card.json",
                        "version": "1.5",
                    },
                },
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "contentUrl": "null",
                    "content": {
                        "type": "AdaptiveCard",
                        "body": [
                            {
                                "type": "TextBlock",
                                "text": f"{card_data['project']['name']} - {card_data['release']['name']}",
                                "wrap": "true",
                            },
                            {
                                "type": "Table",
                                "columns": [
                                    {
                                        "width": 1,
                                    } for _ in range(6) # Hardcoded 6 columns based on headers
                                ],
                                "rows": tickets_by_assignee_rows,
                            },
                        ],
                        "msteams": {
                            "width": "Full",
                        },
                        "$schema": "https://adaptivecards.io/schemas/adaptive-card.json",
                        "version": "1.5",
                    },
                },
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "contentUrl": "null",
                    "content": {
                        "type": "AdaptiveCard",
                        "body": [
                            {
                                "type": "TextBlock",
                                "text": f"{reply_to_message_id}",
                                "wrap": "true",
                            },
                        ],
                        "$schema": "https://adaptivecards.io/schemas/adaptive-card.json",
                        "version": "1.5",
                    },
                },

            ],
        }

    def send_message(self, message: dict) -> None:
        """Send the message to the Teams channel."""
        self.logger.log("Sending the message on the Teams channel... ", nl=False)

        with requests.Session() as s:
            retries = Retry(
                total=5,
                backoff_factor=0.1,
                allowed_methods={"GET", "POST"},
                status_forcelist=[408, 429, 500, 502, 503, 504],
            )

            s.mount("https://", HTTPAdapter(max_retries=retries))

            r = s.post(
                url=f"{config.services.teams.workflow.host}/"
                    f"powerautomate/automations/direct/workflows/"
                    f"{config.services.teams.workflow.id}/"
                    f"triggers/manual/paths/invoke",
                json=message,
                params={
                    "api-version": config.services.teams.workflow.api_version,
                    "sp": "/triggers/manual/run",
                    "sv": "1.0",
                    "sig": config.services.teams.workflow.signature,
                },
            )

            r.raise_for_status()

        self.logger.log("Done!")

