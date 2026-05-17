"""
Celery tasks — M2 scrape, M3 extract, M4 generate.

Planned:
    @celery_app.task
    def scrape_subreddit(subreddit: str, limit: int) -> str: ...

    @celery_app.task
    def extract_pain_points(subreddit: str) -> str: ...

    @celery_app.task
    def generate_opportunities(pain_point_id: str) -> str: ...
"""
