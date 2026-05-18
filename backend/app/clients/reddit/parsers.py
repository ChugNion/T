"""
Map Reddit API payloads → canonical raw dicts → shared Pydantic DTOs.

Transport adapters call these builders so normalizers always see the same shape.
"""

from __future__ import annotations

from typing import Any

from app.schemas.reddit import RedditRawComment, RedditRawSubmission


def _subreddit_name(data: dict[str, Any]) -> str:
    name = data.get("subreddit") or ""
    if name:
        return name
    prefixed = data.get("subreddit_name_prefixed") or ""
    return prefixed.removeprefix("r/").removeprefix("R/")


def submission_dict_from_api_data(
    data: dict[str, Any],
    *,
    transport: str,
) -> dict[str, Any]:
    """Canonical raw snapshot for posts — shared by JSON and OAuth transports."""
    permalink = data.get("permalink") or ""
    if permalink and not permalink.startswith("http"):
        permalink = f"https://www.reddit.com{permalink}"

    return {
        "id": data["id"],
        "subreddit": _subreddit_name(data),
        "title": data.get("title") or "",
        "selftext": data.get("selftext") or "",
        "author": data.get("author"),
        "url": data.get("url"),
        "permalink": permalink or None,
        "score": int(data.get("score") or 0),
        "upvote_ratio": data.get("upvote_ratio"),
        "num_comments": int(data.get("num_comments") or 0),
        "created_utc": float(data.get("created_utc") or 0),
        "is_self": bool(data.get("is_self", True)),
        "link_flair_text": data.get("link_flair_text"),
        "over_18": bool(data.get("over_18")),
        "transport": transport,
        "api_payload": data,
    }


def comment_dict_from_api_data(
    data: dict[str, Any],
    *,
    post_id: str,
    subreddit: str,
    transport: str,
) -> dict[str, Any]:
    return {
        "id": data["id"],
        "post_id": post_id,
        "subreddit": subreddit,
        "body": data.get("body") or "",
        "author": data.get("author"),
        "score": int(data.get("score") or 0),
        "created_utc": float(data.get("created_utc") or 0),
        "parent_id": data.get("parent_id"),
        "is_submitter": bool(data.get("is_submitter")),
        "transport": transport,
        "api_payload": data,
    }


def raw_submission_from_dict(data: dict[str, Any]) -> RedditRawSubmission:
    return RedditRawSubmission(
        id=data["id"],
        subreddit=data["subreddit"],
        title=data.get("title") or "",
        selftext=data.get("selftext") or "",
        author=data.get("author"),
        url=data.get("url"),
        permalink=data.get("permalink"),
        score=int(data.get("score") or 0),
        upvote_ratio=data.get("upvote_ratio"),
        num_comments=int(data.get("num_comments") or 0),
        created_utc=float(data["created_utc"]),
        is_self=bool(data.get("is_self", True)),
        link_flair_text=data.get("link_flair_text"),
        over_18=bool(data.get("over_18", False)),
        raw=data,
    )


def raw_comment_from_dict(data: dict[str, Any]) -> RedditRawComment:
    return RedditRawComment(
        id=data["id"],
        post_id=data["post_id"],
        subreddit=data["subreddit"],
        body=data.get("body") or "",
        author=data.get("author"),
        score=int(data.get("score") or 0),
        created_utc=float(data["created_utc"]),
        parent_id=data.get("parent_id"),
        is_submitter=bool(data.get("is_submitter")),
        raw=data,
    )
