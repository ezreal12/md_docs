# md_docs

웹 페이지 내용을 사용자 요청에 따라 Markdown 문서로 정리하는 작업 절차와 문서를 다루는 저장소입니다. 작업 규칙은 `CLAUDE.md`에 정의되어 있습니다.

Last updated: 2026-12-20

## 주요 기능 / 용도

`CLAUDE.md`에 정의된 작업 흐름은 다음과 같습니다.

- `original_md` 디렉토리에 여러 URL이 포함된 md 문서를 저장하고, 에이전트가 이 문서들을 확인합니다.
- 문서에 기재된 URL의 웹 페이지를 방문해 사용자 요청에 따라 내용을 md 문서로 작성하고 `result_md` 디렉토리에 저장합니다. 문서 종류·요청에 따라 `result_md` 아래에 새 디렉토리를 만들 수 있습니다.
- `original_md` 문서를 열람하고 요청을 모두 수행한 뒤에는 열람한 문서를 `old_md`로 이동합니다.
- 확인할 문서가 많으면 그룹으로 나누어 서브 에이전트를 병렬로 배치해 확인합니다. 모든 문서 확인 후에는 방문할 URL 목록을 그룹으로 나누어 서브 에이전트로 병렬 확인합니다.

## 사용법

- 이 저장소의 작업은 `CLAUDE.md` 절차를 따르는 에이전트가 수행합니다.
- 현재 기본 브랜치(`main`) 커밋에는 `original_md`, `result_md`, `old_md` 디렉토리가 없으므로 작업 시 해당 디렉토리를 생성해 사용해야 합니다.
- 별도의 설치·빌드 스크립트나 패키지 매니페스트는 저장소에 없습니다.

## 저장소 구조

```text
md_docs/
├── CLAUDE.md
└── .mcp-debug-tools/
    └── config.json
```

- `CLAUDE.md` — `original_md` → 웹 페이지 방문 → `result_md` 작성 → `old_md` 이동 절차와 병렬 서브 에이전트 사용 규칙을 정의합니다.
- `.mcp-debug-tools/config.json` — VS Code 인스턴스 ID, 포트(`8890`), PID, 워크스페이스 경로(`/home/heesu/md_docs`)를 담은 설정 파일입니다.

## 요구사항 / 주의사항

- 작업 절차가 에이전트용 지시문(`CLAUDE.md`)으로 작성되어 있으므로, 해당 지시를 따를 수 있는 에이전트 환경이 필요합니다.
- `.mcp-debug-tools/config.json`의 `workspacePath`는 `/home/heesu/md_docs`로 기록되어 있어 다른 환경의 로컬 경로와 다를 수 있습니다.
