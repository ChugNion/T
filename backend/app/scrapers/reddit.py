"""
Reddit scraper via PRAW — implemented in M2.

Planned interface:
    class RedditScraper:
        def fetch_posts(self, subreddit: str, limit: int, sort: str) -> list[RawPost]
        def fetch_comments(self, post_id: str, limit: int) -> list[RawComment]
"""
