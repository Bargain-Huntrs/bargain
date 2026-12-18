"""Community submission/moderation integrity tests."""
import asyncio
import uuid
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.db.models import ArbitrageDeal, DealVote, User, UserSubmittedDeal
from app.routers.community import (
    AURA_DEAL_APPROVED,
    AURA_UPVOTE_RECEIVED,
    AURA_VOTE_BONUS,
    CommentCreateRequest,
    ModerateDealRequest,
    SubmitDealRequest,
    ThreadCreateRequest,
    VoteRequest,
    moderate_deal,
    submit_deal,
    vote_deal,
)


def _user(email, role="customer", aura=0):
    user = User(
        email=email,
        hashed_password="x",
        first_name="Test",
        last_name="User",
        is_active=True,
        role=role,
        aura_points=aura,
    )
    user.id = uuid.uuid4()
    return user


def _submitted_deal(submitter, status="approved"):
    deal = UserSubmittedDeal(
        user_id=submitter.id,
        title="A real markdown",
        url="https://example.com/deal",
        retailer="example",
        status=status,
        upvotes=0,
        downvotes=0,
        score=0,
    )
    deal.id = uuid.uuid4()
    return deal


def test_submission_rejects_unsafe_image_and_bad_prices():
    with pytest.raises(ValidationError):
        SubmitDealRequest(
            title="Bad image",
            url="https://example.com/deal",
            image_url="javascript:alert(1)",
            retailer="example",
        )
    with pytest.raises(ValidationError):
        SubmitDealRequest(
            title="Negative price",
            url="https://example.com/deal",
            retailer="example",
            sale_price=-1,
        )


def test_submission_rejects_sale_above_original(db_mock):
    from app.core.rate_limit import _RATE_LIMIT_STATE

    _RATE_LIMIT_STATE.clear()
    user = _user("submit@test.com")
    body = SubmitDealRequest(
        title="Inverted prices",
        url="https://example.com/deal",
        retailer="example",
        original_price=20,
        sale_price=25,
    )
    request = SimpleNamespace(headers={}, client=SimpleNamespace(host="test"))
    db_mock.first_return_for(UserSubmittedDeal, None)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(submit_deal(body, request, user, db_mock))
    assert exc.value.status_code == 422
    _RATE_LIMIT_STATE.clear()


def test_vote_toggle_reverses_voter_and_submitter_aura(db_mock):
    voter = _user("voter@test.com")
    submitter = _user("submitter@test.com")
    deal = _submitted_deal(submitter)
    db_mock.first_return_for(UserSubmittedDeal, deal)
    db_mock.first_return_for(User, submitter)
    db_mock.first_return_for(DealVote, None)

    result = asyncio.run(vote_deal(deal.id, VoteRequest(vote=1), voter, db_mock))
    assert result["action"] == "voted"
    assert voter.aura_points == AURA_VOTE_BONUS
    assert submitter.aura_points == AURA_UPVOTE_RECEIVED

    vote_row = next(obj for obj in db_mock.added if isinstance(obj, DealVote))
    db_mock.first_return_for(DealVote, vote_row)
    result = asyncio.run(vote_deal(deal.id, VoteRequest(vote=1), voter, db_mock))
    assert result["action"] == "removed"
    assert voter.aura_points == 0
    assert submitter.aura_points == 0


def test_reapproval_does_not_duplicate_promotion_or_mint_aura(db_mock):
    admin = _user("admin@test.com", role="admin")
    submitter = _user("community@test.com")
    deal = _submitted_deal(submitter, status="pending")
    db_mock.first_return_for(UserSubmittedDeal, deal)
    db_mock.first_return_for(User, submitter)
    db_mock.first_return_for(ArbitrageDeal, None)

    with patch("app.routers.community.send_deal_approved_email"):
        asyncio.run(moderate_deal(deal.id, ModerateDealRequest(status="approved"), admin, db_mock))
    assert submitter.aura_points == AURA_DEAL_APPROVED
    promoted_rows = [obj for obj in db_mock.added if isinstance(obj, ArbitrageDeal)]
    assert len(promoted_rows) == 1
    promoted = promoted_rows[0]
    assert deal.promoted_deal_id == promoted.id

    db_mock.first_return_for(ArbitrageDeal, promoted)
    with patch("app.routers.community.send_deal_approved_email"):
        asyncio.run(moderate_deal(deal.id, ModerateDealRequest(status="approved"), admin, db_mock))
    assert submitter.aura_points == AURA_DEAL_APPROVED
    assert len([obj for obj in db_mock.added if isinstance(obj, ArbitrageDeal)]) == 1

    asyncio.run(moderate_deal(deal.id, ModerateDealRequest(status="rejected", rejection_reason="bad link"), admin, db_mock))
    assert promoted.status == "archived"

def test_public_thread_display_names_cannot_be_email_addresses():
    with pytest.raises(ValidationError):
        ThreadCreateRequest(
            title="A real community deal",
            body="Details",
            author_name="shopper@example.com",
            author_email="shopper@example.com",
        )
    with pytest.raises(ValidationError):
        CommentCreateRequest(
            body="Helpful comment",
            author_name="shopper@example.com",
        )

    thread = ThreadCreateRequest(
        title="A real community deal",
        body="Details",
        author_name="shopper",
        author_email="shopper@example.com",
    )
    assert thread.author_name == "shopper"

