#!/usr/bin/env python3
"""
웹 페이지를 마크다운으로 자동 변환하는 웹 스크래퍼

모든 페이지를 동적 페이지로 취급하여 처리:
- Playwright로 전체 렌더링 (JavaScript 실행)
- Trafilatura로 정확한 콘텐츠 추출
- 메타데이터 자동 추출 (제목, 작성자, 날짜)
- 광고/네비게이션/스크립트 자동 제거

지원하는 사이트: Medium, 뉴스, 블로그, Wikipedia 등 모든 웹사이트
"""

import sys
import asyncio
from pathlib import Path
from urllib.parse import urlparse
import trafilatura
from trafilatura import extract
from playwright.async_api import async_playwright


class WebScraperToMarkdown:
    """웹 페이지를 마크다운으로 변환하는 클래스"""

    def __init__(self, output_dir="result_md"):
        """초기화"""
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }

    def preprocess_html(self, html):
        """
        HTML을 전처리하여 불필요한 요소 제거
        광고, 댓글, 추천, 사이드바 등을 사전에 제거
        """
        try:
            from bs4 import BeautifulSoup

            soup = BeautifulSoup(html, 'html.parser')

            # 제거할 태그들
            for tag in soup.find_all(['script', 'style', 'noscript']):
                tag.decompose()

            # 불필요한 클래스/ID를 가진 섹션 제거
            unwanted_selectors = [
                '.comment', '#comment',
                '.comments', '#comments',
                '.ad', '.ads', '.advertisement',
                '.sidebar', '.recommend', '.recommended',
                '.related', '.share', '.sharing',
                '[class*="comment"]', '[class*="ad"]',
                '[id*="comment"]', '[id*="ad"]'
            ]

            for selector in unwanted_selectors:
                for element in soup.select(selector):
                    element.decompose()

            return str(soup)
        except ImportError:
            # BeautifulSoup이 없으면 그냥 반환
            return html

    async def fetch_page(self, url):
        """
        Playwright로 페이지를 로드하여 렌더링된 HTML 반환
        모든 JavaScript가 실행된 상태의 HTML을 반환
        """
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                context = await browser.new_context(user_agent=self.headers['User-Agent'])
                page = await context.new_page()

                # 페이지 로드 및 모든 네트워크 요청 완료 대기
                await page.goto(url, wait_until='networkidle', timeout=30000)

                # 동적 콘텐츠 렌더링 완료 대기
                await asyncio.sleep(2)

                # 렌더링된 HTML 획득
                html = await page.content()

                # HTML 전처리 (불필요한 요소 제거)
                html = self.preprocess_html(html)

                await context.close()
                await browser.close()

                return html
        except Exception as e:
            print(f"  오류: {str(e)}")
            return None

    def extract_content(self, html):
        """
        HTML에서 사용자에게 필요한 정보 추출
        Trafilatura로 메인 콘텐츠와 메타데이터 추출
        """
        if not html:
            return None

        try:
            # Trafilatura로 콘텐츠 추출 (마크다운 형식)
            content = extract(html, output_format='markdown', include_tables=True, favor_precision=True)

            # 메타데이터 추출
            metadata = trafilatura.extract_metadata(html)

            # 콘텐츠 검증
            if not content or len(content.strip()) < 100:
                return None

            # 데이터 반환
            return {
                'content': content.strip(),
                'title': metadata.title if metadata else None,
                'author': metadata.author if metadata else None,
                'date': metadata.date if metadata else None,
            }
        except Exception:
            return None

    def generate_filename(self, url, title):
        """URL과 제목으로 파일명 생성"""
        parsed_url = urlparse(url)
        domain = parsed_url.netloc.replace('www.', '').split('.')[0]

        if title:
            # 제목에서 알파벳, 숫자, 공백만 유지
            clean_title = "".join(c for c in title if c.isalnum() or c.isspace())
            clean_title = clean_title.strip()[:50]
        else:
            clean_title = "webpage"

        filename = f"{domain}_{clean_title}".replace(" ", "_").lower()
        return filename

    def save_markdown(self, filename, data, url):
        """마크다운 파일로 저장"""
        file_path = self.output_dir / f"{filename}.md"

        # 중복 파일명 처리
        counter = 1
        while file_path.exists():
            file_path = self.output_dir / f"{filename}_{counter}.md"
            counter += 1

        # 메타데이터 추출
        title = data.get('title') or 'Untitled'
        author = data.get('author')
        date = data.get('date')
        content = data.get('content', '')

        # 마크다운 파일 작성
        lines = [f"# {title}", ""]

        # 메타데이터 섹션
        metadata_lines = [f"**URL:** {url}"]
        if author:
            metadata_lines.append(f"**작성자:** {author}")
        if date:
            metadata_lines.append(f"**날짜:** {date}")

        lines.extend(metadata_lines)
        lines.append("")
        lines.append("---")
        lines.append("")

        # 본문
        lines.append(content)

        # 파일 저장
        file_content = '\n'.join(lines)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(file_content)

        return file_path

    async def scrape_and_convert(self, url):
        """URL을 방문하고 마크다운으로 변환"""
        print(f"처리 중: {url}")

        # URL 정규화
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url

        # 페이지 로드 (렌더링)
        print("  페이지 로드 중...", end=" ", flush=True)
        html = await self.fetch_page(url)

        if not html:
            print("✗")
            return None

        print("✓")

        # 콘텐츠 추출
        print("  콘텐츠 추출 중...", end=" ", flush=True)
        data = self.extract_content(html)

        if not data:
            print("✗")
            return None

        print("✓")

        # 파일 저장
        print("  파일 저장 중...", end=" ", flush=True)
        filename = self.generate_filename(url, data.get('title'))
        file_path = self.save_markdown(filename, data, url)
        print("✓")

        print(f"  저장 위치: {file_path}")
        return file_path


async def main():
    """메인 함수"""
    if len(sys.argv) < 2:
        print("사용법: python web_scraper.py <URL> [<URL> ...]")
        print("\n예시:")
        print("  python web_scraper.py https://medium.com/@author/article")
        print("  python web_scraper.py https://example.com https://wikipedia.org")
        sys.exit(1)

    scraper = WebScraperToMarkdown()
    urls = sys.argv[1:]
    successful = 0
    failed = 0

    print()
    for url in urls:
        result = await scraper.scrape_and_convert(url)
        if result:
            successful += 1
        else:
            failed += 1
        print()

    print(f"완료: 성공 {successful}개, 실패 {failed}개")


if __name__ == "__main__":
    asyncio.run(main())
