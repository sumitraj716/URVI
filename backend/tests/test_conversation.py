"""Deterministic conversation validation without any model or database."""

from unittest import TestCase
from uuid import uuid4

from fastapi import HTTPException
from pydantic import ValidationError

from backend.agents.conversation import Decision, Memory, Turn, details, requested_action
from backend.auth import Identity
from backend.models import Role


class ConversationUnitTests(TestCase):
    def test_queries_and_explicit_commands(self) -> None:
        for text in ("मेरी बुकिंग कहाँ है?", "आज कितनी बुकिंग आई?", "bookings", "ready orders"):
            self.assertIsNone(requested_action(text))
        for text, action in (("DAP बुक करो", "book"), ("record a sale", "sale"),
                             ("mark ready", "ready"), ("cancel booking", "cancel")):
            self.assertEqual(requested_action(text), action)
        with self.assertRaises(HTTPException):
            requested_action("accept or reject")

    def test_decision_is_closed_and_bound_to_turn(self) -> None:
        for body in ({"decision": "confirm"}, {"turn_id": uuid4(), "decision": "yes"},
                     {"turn_id": uuid4(), "decision": "confirm", "message": "change quantity"}):
            with self.assertRaises(ValidationError):
                Decision.model_validate(body)
        for body in ({}, {"turn_id": uuid4()}, {"confirmed": True}, {"bags": False}):
            with self.assertRaises(ValidationError):
                Turn.model_validate(body)

    def test_pickup_tokens_rejected_before_persistence(self) -> None:
        for field in ("message", "instructions", "product", "reason"):
            with self.assertRaises(ValidationError):
                Turn.model_validate({field: "code 123456ABCDEF"})

    def test_inferred_quantity_and_limits(self) -> None:
        actor = Identity(id=uuid4(), username="example", role=Role.kisan)
        state = Memory(topic="availability")
        details(state, Turn(message="दू बोरी"), actor)
        self.assertEqual((state.fields.action, state.fields.bags), ("book", 2))
        for text in ("book 2 bags 3 bags", "book 0 bags", "book -1 bag", "book 1000000001 bags"):
            with self.assertRaises(HTTPException):
                details(Memory(), Turn(message=text), actor)
