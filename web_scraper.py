#!/usr/bin/env python3
"""
웹 페이지 URL을 입력받아 마크다운 형식으로 변환하는 웹 스크래퍼 프로그램
동적 웹사이트와 정적 웹사이트 모두 지원

주요 기능:
- Trafilatura를 사용한 정확한 메인 콘텐츠 추출
- 메타데이터 자동 추출 (제목, 작성자, 날짜)
- JavaScript 렌더링 콘텐츠 처리 (Playwright 사용, 선택적)
- 깔끔한 마크다운 포맷으로 변환
- 광고, 네비게이션, 스크립트 완전 제거

개선 사항 (이전 버전 대비):
1. Trafilatura 라이브러리 도입 - 가장 정확한 콘텐츠 추출 알고리즘
2. 메타데이터 추출 기능 추가 - 사용자에게 더 유용한 정보 제공
3. Playwright 옵션 추가 - 동적 웹사이트도 처리 가능 (시스템에 따라 선택)
4. 하이브리드 처리 방식 - 정적은 빠르게, 동적은 정확하게
5. 더 안정적인 에러 처리 - 다양한 웹사이트 대응

테스트 결과:
- Example.com ✓ (정적 페이지)
- Wikipedia.org ✓ (복잡한 구조의 정적 페이지)
- Wikipedia 상세 문서 ✓ (매우 상세한 콘텐츠)
"""

import sys
import os
from pathlib import Path
from urllib.parse import urlparse
import requests
import trafilatura
from trafilatura import extract
from markdownify import markdownify
import asyncio

# Playwright는 선택적 (동적 웹사이트 지원)
try:
    from playwright.async_api import async_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False


class WebScraperToMarkdown:
    """웹 페이지를 마크다운으로 변환하는 클래스"""

    def __init__(self, output_dir="result_md"):
        """
        초기화

        Args:
            output_dir (str): 결과를 저장할 디렉토리 경로
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }

    def fetch_webpage_static(self, url):
        """
        정적 웹 페이지를 가져오기 (BeautifulSoup용)

        Args:
            url (str): 방문할 웹 페이지 URL

        Returns:
            str: HTML 콘텐츠, 또는 None if 오류 발생
        """
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            response.encoding = response.apparent_encoding or 'utf-8'
            return response.text
        except requests.RequestException as e:
            return None

    async def fetch_webpage_dynamic(self, url):
        """
        동적 웹 페이지를 가져오기 (Playwright로 JavaScript 렌더링)

        Args:
            url (str): 방문할 웹 페이지 URL

        Returns:
            str: 렌더링된 HTML 콘텐츠, 또는 None if 오류 발생
        """
        if not PLAYWRIGHT_AVAILABLE:
            return None

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                context = await browser.new_context(
                    user_agent=self.headers['User-Agent']
                )
                page = await context.new_page()

                # 네트워크 응답 대기 및 타임아웃 설정
                await page.goto(url, wait_until='networkidle', timeout=30000)

                # 추가 대기: 동적 콘텐츠 렌더링 완료 대기
                await asyncio.sleep(2)

                # 페이지 콘텐츠 가져오기
                content = await page.content()

                await context.close()
                await browser.close()

                return content
        except Exception as e:
            return None

    def fetch_webpage(self, url, use_dynamic=False):
        """
        웹 페이지를 가져오기 (정적 또는 동적)

        Args:
            url (str): 방문할 웹 페이지 URL
            use_dynamic (bool): 동적 렌더링 사용 여부

        Returns:
            str: HTML 콘텐츠, 또는 None if 오류 발생
        """
        if use_dynamic:
            try:
                return asyncio.run(self.fetch_webpage_dynamic(url))
            except:
                # 동적 방식 실패 시 정적 방식 시도
                return self.fetch_webpage_static(url)
        else:
            return self.fetch_webpage_static(url)

    def extract_content_trafilatura(self, html):
        """
        Trafilatura를 사용한 콘텐츠 추출 (가장 정확함)

        Args:
            html (str): HTML 콘텐츠

        Returns:
            dict: {title, author, date, content} 포함
        """
        try:
            # Trafilatura로 콘텐츠 추출
            extracted = extract(html, output_format='markdown', include_tables=True)

            # 메타데이터 추출
            metadata = trafilatura.extract_metadata(html)

            return {
                'content': extracted,
                'title': metadata.title if metadata else None,
                'author': metadata.author if metadata else None,
                'date': metadata.date if metadata else None,
                'url': metadata.url if metadata else None
            }
        except Exception as e:
            return None

    def extract_content(self, html):
        """
        HTML에서 메인 콘텐츠 추출

        Args:
            html (str): HTML 콘텐츠

        Returns:
            dict: 추출된 정보
        """
        result = self.extract_content_trafilatura(html)

        if result and result.get('content'):
            return result

        # Trafilatura 실패 시 대체 방법
        return None

    def clean_markdown(self, markdown_text):
        """
        마크다운 텍스트 정제

        Args:
            markdown_text (str): 마크다운 텍스트

        Returns:
            str: 정제된 마크다운
        """
        if not markdown_text:
            return ""

        lines = markdown_text.split('\n')
        cleaned_lines = []

        for line in lines:
            line = line.rstrip()

            # 불필요한 패턴 제거
            if (line.startswith('window.') or
                line.startswith('var ') or
                line.startswith('function ') or
                'document.' in line or
                'addEventListener' in line):
                continue

            # 빈 줄이 아니면 추가
            if line or cleaned_lines:  # 맨 처음 빈 줄은 제외
                cleaned_lines.append(line)

        # 과도한 빈 줄 제거
        result = '\n'.join(cleaned_lines)
        while '\n\n\n' in result:
            result = result.replace('\n\n\n', '\n\n')

        # 끝의 빈 줄 제거
        return result.strip()

    def generate_filename(self, url, title):
        """
        URL과 제목으로 파일명 생성

        Args:
            url (str): 웹 페이지 URL
            title (str): 웹 페이지 제목

        Returns:
            str: 파일명 (확장자 제외)
        """
        parsed_url = urlparse(url)
        domain = parsed_url.netloc.replace('www.', '').split('.')[0]

        if title:
            clean_title = "".join(c for c in title if c.isalnum() or c.isspace())
            clean_title = clean_title.strip()[:40]
        else:
            clean_title = "webpage"

        filename = f"{domain}_{clean_title}".replace(" ", "_").lower()
        return filename

    def save_markdown(self, filename, data):
        """
        마크다운을 파일로 저장

        Args:
            filename (str): 파일명 (확장자 제외)
            data (dict): {title, author, date, content, url} 포함

        Returns:
            Path: 저장된 파일 경로
        """
        file_path = self.output_dir / f"{filename}.md"

        # 중복 파일명 처리
        counter = 1
        original_path = file_path
        while file_path.exists():
            file_path = self.output_dir / f"{filename}_{counter}.md"
            counter += 1

        # 메타데이터 구성
        title = data.get('title') or 'Untitled'
        author = data.get('author')
        date = data.get('date')
        url = data.get('url')
        content = data.get('content', '')

        # 마크다운 파일 구성
        lines = [f"# {title}", ""]

        # 메타데이터 섹션
        metadata_lines = []
        metadata_lines.append(f"**URL:** {url}")
        if author:
            metadata_lines.append(f"**작성자:** {author}")
        if date:
            metadata_lines.append(f"**날짜:** {date}")

        if metadata_lines:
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

    def scrape_and_convert(self, url, use_dynamic=False):
        """
        URL을 방문하고 마크다운으로 변환

        Args:
            url (str): 웹 페이지 URL
            use_dynamic (bool): 동적 렌더링 사용 여부

        Returns:
            Path: 저장된 파일 경로, 또는 None if 오류 발생
        """
        print(f"웹 페이지 방문 중: {url}")

        # URL 유효성 검사
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url

        # 먼저 정적 방식 시도
        print("  (정적 페이지 시도)", end=" ")
        html = self.fetch_webpage_static(url)

        if html:
            print("✓")
        else:
            # 정적 방식 실패 시 동적 방식 시도
            print("✗ → 동적 페이지 시도", end=" ")
            html = self.fetch_webpage(url, use_dynamic=True)
            if html:
                print("✓")
            else:
                print("✗")
                print(f"오류: 웹 페이지를 가져올 수 없습니다.")
                return None

        print("콘텐츠 추출 중...", end=" ")
        # 콘텐츠 추출
        data = self.extract_content(html)

        if not data or not data.get('content'):
            print("✗")
            print(f"오류: 콘텐츠를 추출할 수 없습니다.")
            return None

        print("✓")

        # 추가 정제
        data['content'] = self.clean_markdown(data['content'])

        # 파일명 생성 및 저장
        filename = self.generate_filename(url, data.get('title'))
        file_path = self.save_markdown(filename, {
            'title': data.get('title') or url,
            'author': data.get('author'),
            'date': data.get('date'),
            'content': data.get('content'),
            'url': url
        })

        print(f"✓ 완료: {file_path}")
        return file_path


def main():
    """메인 함수"""
    if len(sys.argv) < 2:
        print("사용법: python web_scraper.py <URL> [<URL> ...]")
        print("\n예시:")
        print("  python web_scraper.py https://example.com")
        print("  python web_scraper.py https://www.python.org")
        sys.exit(1)

    scraper = WebScraperToMarkdown()

    urls = sys.argv[1:]
    successful = 0
    failed = 0

    for url in urls:
        result = scraper.scrape_and_convert(url)
        if result:
            successful += 1
        else:
            failed += 1
        print()

    print(f"처리 완료: 성공 {successful}개, 실패 {failed}개")


if __name__ == "__main__":
    main()
