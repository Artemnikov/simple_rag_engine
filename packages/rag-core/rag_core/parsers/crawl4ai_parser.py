"""Web parser via Crawl4AI.

Two modes:
- single URL: fetch + render JS, extract clean markdown
- recursive crawl: BFS within depth + same-domain filter

Each fetched page becomes one ParseResult (we yield, not return one big doc).
The caller decides whether to create one Document per page or aggregate.
"""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass

from ..logging import get_logger
from ..types import SourceType
from . import ParseResult, markdown_to_parse_result

log = get_logger(__name__)


@dataclass
class CrawlConfig:
    depth: int = 0                # 0 = single page; >=1 = BFS depth
    same_domain: bool = True
    max_pages: int = 100
    word_count_threshold: int = 100


async def parse_url(url: str, config: CrawlConfig | None = None) -> AsyncIterator[ParseResult]:
    """Yield one ParseResult per crawled page."""
    cfg = config or CrawlConfig()
    if cfg.depth <= 0:
        async for r in _single(url):
            yield r
    else:
        async for r in _deep(url, cfg):
            yield r


async def _single(url: str) -> AsyncIterator[ParseResult]:
    from crawl4ai import AsyncWebCrawler, CrawlerRunConfig

    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(url=url, config=CrawlerRunConfig())
        if not result.success:
            raise RuntimeError(f"Crawl failed for {url}: {result.error_message}")
        yield _to_parse_result(result.url, result.markdown.raw_markdown, source_type=SourceType.URL)


async def _deep(start_url: str, cfg: CrawlConfig) -> AsyncIterator[ParseResult]:
    from crawl4ai import AsyncWebCrawler, CrawlerRunConfig
    from crawl4ai.content_scraping_strategy import LXMLWebScrapingStrategy
    from crawl4ai.deep_crawling import BFSDeepCrawlStrategy

    run_cfg = CrawlerRunConfig(
        deep_crawl_strategy=BFSDeepCrawlStrategy(
            max_depth=cfg.depth,
            include_external=not cfg.same_domain,
            max_pages=cfg.max_pages,
        ),
        scraping_strategy=LXMLWebScrapingStrategy(),
        word_count_threshold=cfg.word_count_threshold,
    )
    async with AsyncWebCrawler() as crawler:
        results = await crawler.arun(start_url, config=run_cfg)
        for r in results:
            if not r.success or not r.markdown:
                log.warning("crawl_page_failed", url=getattr(r, "url", "?"), err=r.error_message)
                continue
            yield _to_parse_result(r.url, r.markdown.raw_markdown, source_type=SourceType.CRAWL)


def _to_parse_result(url: str, markdown: str, *, source_type: SourceType) -> ParseResult:
    title = _title_from_markdown(markdown) or url
    return markdown_to_parse_result(
        markdown, title=title, source_type=source_type, extra={"url": url}
    )


def parse_url_sync(url: str, config: CrawlConfig | None = None) -> list[ParseResult]:
    """Sync convenience for Celery contexts."""
    async def _collect() -> list[ParseResult]:
        return [r async for r in parse_url(url, config)]

    return asyncio.run(_collect())


def _title_from_markdown(md: str) -> str | None:
    for line in md.splitlines():
        s = line.strip()
        if s.startswith("# "):
            return s[2:].strip() or None
        if s:
            return s[:120]
    return None
