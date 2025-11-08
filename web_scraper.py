#!/usr/bin/env python3
"""
웹 페이지 URL을 입력받아 마크다운 형식으로 변환하는 웹 스크래퍼 프로그램
"""

import sys
import os
from pathlib import Path
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup
from markdownify import markdownify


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
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }

    def fetch_webpage(self, url):
        """
        웹 페이지를 가져오기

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
            print(f"오류: 웹 페이지를 가져올 수 없습니다. ({e})")
            return None

    def _should_remove_element(self, tag):
        """
        불필요한 요소인지 판단

        Args:
            tag: BeautifulSoup 태그

        Returns:
            bool: 제거해야 하면 True
        """
        try:
            if not tag or not hasattr(tag, 'name'):
                return False

            tag_name = tag.name

            # 구조적/기능적 요소
            if tag_name in ['script', 'style', 'noscript', 'meta', 'link', 'iframe',
                            'header', 'nav', 'footer', 'aside', 'form']:
                return True

            # 클래스와 ID 안전하게 가져오기
            try:
                class_name = tag.get('class', [])
            except:
                class_name = []

            try:
                tag_id = tag.get('id', '')
            except:
                tag_id = ''

            # 불필요한 클래스/ID 키워드
            unwanted_keywords = [
                'ad', 'advertisement', 'ads', 'banner', 'advert',
                'recommend', 'related', 'suggested', 'trending', 'popular',
                'share', 'sharing', 'social', 'twitter', 'facebook',
                'navigation', 'menu', 'navbar', 'breadcrumb',
                'sidebar', 'aside', 'widget', 'footer', 'header',
                'subscribe', 'signup', 'signin', 'paywall', 'modal',
                'comments', 'comment-', 'reply', 'button-share',
                'dialog', 'popup', 'overlay', 'cookie', 'notification'
            ]

            # 클래스 확인
            if isinstance(class_name, list):
                for cls in class_name:
                    if any(keyword in cls.lower() for keyword in unwanted_keywords):
                        return True
            else:
                if any(keyword in str(class_name).lower() for keyword in unwanted_keywords):
                    return True

            # ID 확인
            if tag_id and any(keyword in str(tag_id).lower() for keyword in unwanted_keywords):
                return True

            return False
        except Exception:
            return False

    def extract_content(self, html):
        """
        HTML에서 메인 콘텐츠 추출

        Args:
            html (str): HTML 콘텐츠

        Returns:
            tuple: (제목, 본문 HTML)
        """
        soup = BeautifulSoup(html, 'html.parser')

        # 제목 추출 (meta 태그 제거 전에)
        title = ""
        og_title = soup.find('meta', attrs={'property': 'og:title'})
        if og_title:
            title = og_title.get('content', '')
        else:
            title_tag = soup.find('meta', attrs={'name': 'title'})
            if title_tag:
                title = title_tag.get('content', '')
            elif soup.title and soup.title.string:
                title = soup.title.string

        # 모든 불필요한 요소 제거
        for tag in soup.find_all(True):
            if self._should_remove_element(tag):
                tag.decompose()

        # 메인 콘텐츠 추출 (article, main 등 선호도 높은 태그)
        main_content = None
        selectors = [
            'article',
            'main',
            '[role="main"]',
            '.article-body',
            '.article-content',
            '.post-content',
            '.entry-content',
            '.story',
            '.content-main',
        ]

        for selector in selectors:
            main_content = soup.select_one(selector)
            if main_content:
                break

        # 찾지 못한 경우 가장 큰 텍스트 컨테이너 찾기
        if not main_content:
            body = soup.find('body')
            if body:
                main_content = body

        # 추가 정제 - 남은 불필요한 요소 제거
        if main_content:
            for tag in main_content.find_all(True):
                if self._should_remove_element(tag):
                    tag.decompose()

        return title, str(main_content) if main_content else ""

    def html_to_markdown(self, html):
        """
        HTML을 마크다운으로 변환

        Args:
            html (str): HTML 콘텐츠

        Returns:
            str: 마크다운 형식의 텍스트
        """
        markdown = markdownify(html, heading_style="atx", escape_misc=False)

        # 텍스트 정제
        lines = markdown.split('\n')
        cleaned_lines = []

        for line in lines:
            # 과도한 공백 제거
            line = line.strip()

            # 불필요한 텍스트 패턴 제거
            # JavaScript 코드나 JSON 같은 것들 필터링
            if (line.startswith('window.') or
                line.startswith('var ') or
                line.startswith('function ') or
                line.startswith('{') or
                'document.' in line or
                'addEventListener' in line or
                'innerHTML' in line or
                'querySelector' in line or
                '___' in line or
                'window\\' in line):
                continue

            # 비어있지 않은 라인만 추가
            if line:
                cleaned_lines.append(line)

        # 과도한 빈 줄 제거 (연속된 3개 이상의 빈 줄을 2개로 제한)
        result = '\n'.join(cleaned_lines)
        while '\n\n\n' in result:
            result = result.replace('\n\n\n', '\n\n')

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
        # URL에서 도메인 추출
        parsed_url = urlparse(url)
        domain = parsed_url.netloc.replace('www.', '').split('.')[0]

        # 제목 정규화
        if title:
            # 특수문자 제거 및 길이 제한
            clean_title = "".join(c for c in title if c.isalnum() or c.isspace())
            clean_title = clean_title.strip()[:50]
        else:
            clean_title = "webpage"

        filename = f"{domain}_{clean_title}".replace(" ", "_").lower()
        return filename

    def save_markdown(self, filename, title, markdown_content, url):
        """
        마크다운을 파일로 저장

        Args:
            filename (str): 파일명 (확장자 제외)
            title (str): 페이지 제목
            markdown_content (str): 마크다운 콘텐츠
            url (str): 원본 URL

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

        # 파일 내용 생성 (메타데이터 포함)
        content = f"""# {title}

**원본 URL:** {url}

---

{markdown_content}
"""

        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)

        return file_path

    def scrape_and_convert(self, url):
        """
        URL을 방문하고 마크다운으로 변환

        Args:
            url (str): 웹 페이지 URL

        Returns:
            Path: 저장된 파일 경로, 또는 None if 오류 발생
        """
        print(f"웹 페이지 방문 중: {url}")

        # URL 유효성 검사
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url

        # 웹 페이지 가져오기
        html = self.fetch_webpage(url)
        if not html:
            return None

        print("콘텐츠 추출 중...")
        # 콘텐츠 추출
        title, content_html = self.extract_content(html)

        print("마크다운으로 변환 중...")
        # 마크다운 변환
        markdown = self.html_to_markdown(content_html)

        # 파일명 생성 및 저장
        filename = self.generate_filename(url, title)
        file_path = self.save_markdown(filename, title or url, markdown, url)

        print(f"✓ 완료: {file_path}")
        return file_path


def main():
    """메인 함수"""
    if len(sys.argv) < 2:
        print("사용법: python web_scraper.py <URL> [<URL> ...]")
        print("\n예시:")
        print("  python web_scraper.py https://medium.com/@user/article")
        print("  python web_scraper.py https://example.com/article1 https://example.com/article2")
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
