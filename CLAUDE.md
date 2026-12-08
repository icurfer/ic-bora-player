# Claude 프로젝트 지침

공통 규칙은 AGENTS.md와 동기화한다. 버전 정책 원문은 docs/RELEASING.md다.

<!-- praxis:shared:begin -->
# ic-bora-player (Bora · 보라)

libmpv 를 재생 엔진으로 쓰는 GTK 프론트엔드. 국내 자막(CP949 인코딩 오탐, 한·영 통합 SAMI)
문제를 mpv 에 넘기기 **전에** 전처리로 해결하는 것이 이 프로젝트의 존재 이유다.

> **현재 상태: Ubuntu 26.04 에서 동작 · deb 배포 중.** 22.04·24.04 는 미검증(연기).
> 제품 정의는 v0.3 에서 "보면서 배우는 도구"로 넓어졌다 — 재생·자막에 더해 메모·핀·구간
> 반복·클립 내보내기까지가 범위다. 기획서는 로컬 `docs/spec/`에 주제별로 쌓인다. 공개 안내는 `docs/README.md`에 둔다.

## 구성 지도

| 구성요소 | 위치 | 역할 |
|---|---|---|
| UI | `src/bora/window.py` | GTK4 + libadwaita. 위젯은 **libadwaita 1.1 범위**를 지킨다 |
| 재생 엔진 | **외부 libmpv** | 디코딩·하드웨어 가속·렌더·싱크. **직접 구현하지 않는다** |
| 엔진 바인딩 | `src/bora/player.py` · `glarea.py` | python-mpv(ctypes) ↔ GtkGLArea 렌더 컨텍스트 |
| 자막 전처리기 | `src/bora/subtitle/` | 인코딩 2단 탐지 → SAMI 클래스 분리 → UTF-8 임시파일 → `--sub-file` 주입 |
| 학습 도구 | `src/bora/notes/` · `state.py` | 마크다운 사이드카 메모, 핀·이어보기 |
| 클립 | `src/bora/clip/` | 구간을 담아 ffmpeg 로 잘라내고 이어붙인다. **인코딩을 직접 구현하지 않는다** |
| 음성 인식 | `src/bora/stt/` | 선택 venv · 별도 프로세스. 없어도 본체가 멀쩡해야 한다 |
| Codex 연동 | `src/bora/ai/` | 기본 포함 UI · 로컬 Codex 별도 프로세스. 메모 위/대화 아래 동시 표시 |
| **플랫폼 분기** | `src/bora/platform/{linux,windows,macos,android}/` | 갈림길은 **전부 여기**. 본체에 `if windows` 를 흩지 않는다 |
| 배포 | `scripts/build-deb.sh` → `dist/*.deb` | 26.04 검증 완료. Flatpak 은 22.04 대응과 함께 재검토 |
| 버전 정책 | `version` · `docs/RELEASING.md` | 릴리스 단위 SemVer. 개발 커밋마다 올리지 않는다 |

## 포탈 task와 인계
- [task 관리 정책](docs/TASK_MANAGEMENT.md)을 따른다. 대상은 icurfer.com의 **ic-bora(ID 26)**이며 `.claude/task-space`가 공통 선언이다.
- 세션 시작·착수 전에 목록과 대상 task의 상세·댓글을 확인한다. 담당·현재 상태·인계는 포탈에, 상세 기획·검증 근거는 로컬에 보존한다. 공개 요약과 task ID·커밋을 연결한다.
- 사용자 지시 범위의 작업은 등록·착수·결과 기록까지 수행한다. 타인 작업 인수·초대·삭제·대량 등록은 별도 지시 없이 하지 않는다.
- Linux 완료와 Windows 후속을 구분한다. 검증·push·필요한 CI 및 task 수용 기준을 충족한 뒤 완료 처리한다. 접속 실패·미검증은 그대로 기록한다.

## 변경 크기 — 워크플로를 먼저 고른다 (건너뛰지 않는다)
오타 하나에 문서 네 개를 요구하면 사람이 체계를 우회하고, 그러면 체계가 죽는다.
크기를 먼저 재고 맞는 워크플로를 탄다.

**큰 변경** — 다음 중 **하나라도** 해당: 소스 파일 추가, 100줄 이상 코드 변경, 새 API·의존성,
인프라 변경, 규칙 변경. → 아래 전체 절차.

**작은 변경** — 위에 해당 없음(오타, 문구 수정, 소규모 버그픽스). → `spec`/`scope`/`deferred` 생략:
고치고, 필요한 검증과 `CHANGELOG`의 Unreleased 항목, `backlog.md`를 갱신한다. 버전 증가는 요구하지 않는다.

### 큰 변경 작업 순서
1. **백로그 먼저 확인** — 새 기획 전에 `docs/requirements/backlog.md` 를 읽고, 처리한 항목은 ✅ + 검증 상태를 표기하고, 출시 전에는 Unreleased로 기록한다.
2. **`docs/spec/<주제>.md`** (기획서) — 최신본을 복제해 diff 로 수정. 새 기능은 **배치 위치 / 설정·비밀값 보관 위치 / 따르는 기존 패턴** 세 줄을 반드시 적는다.
3. **`docs/scope/<주제>.md`** — MVP 범위를 파일·함수 단위로.
4. **`docs/deferred/<주제>.md`** — MVP 밖 항목을 옮긴다.
5. 구현.
6. 사용자에게 보이는 변경은 `CHANGELOG.md`의 **Unreleased**에 모은다. 릴리스 준비 때만 버전을 확정한다.
7. **`docs/done/<주제>-YYYYMMDD.md`** + `CHANGELOG` 한 줄 + 백로그 ✅.

## 위임된 책임 (지시 없이 에이전트가 한다)
- 작업 시작 전에 [공통 릴리스 정책](docs/RELEASING.md)을 읽고 따른다. Codex와 Claude 모두 동일하다.
- 코드·문서·기획·세션 변경은 버전 증가 사유가 아니다. 패키지 검사·빌드·업로드는 GitHub Actions에서 수행한다. 로컬에서 배포 패키지를 만들지 않는다. 실제 CI 성공과 업로드를 확인한다.
- `version`은 한 줄의 정식 버전 또는 `X.Y.Z-dev.N`/`alpha.N`/`beta.N`/`rc.N`이다.
- 개발본·출시 후보·정식 배포를 구분한다. 버전만 보고 검증·설치·배포 완료를 추정하지 않는다.
- 제품 호환성 범위는 CLI, 메모·설정·대화 파일과 사용자 작업 흐름이다. 상세 기준은 릴리스 정책에 둔다.
- 공개된 버전/태그/설치파일을 덮어쓰거나 이력을 재작성하지 않는다. 새 바이너리는 Releases 첨부로 배포한다.
- 개발 중에도 소스 커밋·push는 가능하다. 미검증 항목을 명시하고 릴리스/설치 완료로 보고하지 않는다.
- 코드 변경 → 검증 → 커밋까지 끝났으면 **push 까지가 한 사이클**이다. 별도 지시를 기다리지 않는다.
  (예외로 사전 확인: force push, main 외 브랜치, 다른 저장소.)

## 하지 말 것 (Do NOT)
- **재생 엔진·코덱·필터·싱크를 직접 구현하지 않는다.** 전부 libmpv/ffmpeg 에 위임한다.
  (why: 기획서 §3-3 의 비목표. 엔진에 손대기 시작하면 유지비가 프로젝트를 삼킨다.)
- **자막 문제를 추정으로 고치지 않는다.** 재현 명령과 실측을 `docs/research/` 에 먼저 남긴다.
  (why: P1~P4 는 전부 실측으로 확정했다. 추정으로 고치면 원인이 다를 때 재발한다.)
- **무거운 선택 기능을 본체에 끌어들이지 않는다** — 별도 venv·별도 프로세스로 뗀다.
  (why: STT 모델만 436 MB 다. 재생만 하려는 사람에게 그 비용을 물리지 않는다.)
- **조용한 실패를 만들지 않는다.** 외부 도구가 오류 없이 잘못된 결과를 내는 자리를 찾아
  우리가 먼저 판정한다 (자막 인코딩, 클립 이어붙이기의 코덱 대조).
  (why: 두 번 다 실측에서 ffmpeg 이 '성공'하며 깨진 결과를 냈다. 사용자는 한참 뒤에 발견한다.)
- **Ubuntu 22.04 에서 못 도는 API 를 배포 방식 확정 전에 쓰지 않는다** (libadwaita 1.4+ 위젯 등).
  (why: 기획서 §4 — 22.04~26.04 전부 지원이 제약이고, 그 제약이 스택을 결정한다.)
- **한자를 쓰지 않는다.** 등급·범주도 한글("높음/보통/낮음")이나 기호로 적는다.
  (why: 읽는 사람이 한자를 알아보지 못한다. Gate F 가 커밋을 막는다.)
- **플랫폼 분기를 본체에 흩지 않는다.** `sys.platform`·`if windows` 는 `platform/` 안에서만.
  새 플랫폼을 더할 때는 폴더를 만들고 `platform/base.py` 의 이름을 전부 채운다
  (`tests/test_platform.py` 가 빠진 이름을 잡는다).
  (why: 지원 플랫폼이 넷이 되면 흩어진 분기는 어디를 고쳐야 할지 알 수 없게 된다.)
- **검증하지 않은 플랫폼을 "지원한다"고 적지 않는다.** 실기로 돌려 본 것만 ✅ 로 쓴다.
  지금 검증된 것은 **리눅스(Ubuntu 26.04)뿐**이다.
- **빌드·체크가 실패하면 push 하지 않는다** — `check && commit && push` 로 묶는다.
- **`sed` 블라인드 치환으로 코드를 고치지 않는다** — 정확히 일치하는 편집만 한다.
  (why: 엉뚱한 곳이 같이 치환돼 파일이 깨진 적이 있다.)
- **진단을 건너뛰는 "빠른 수정"을 제안하지 않는다** — 진단 → 기획 → 구현 순서를 지킨다.
- **AI 에이전트를 커밋 작성자로 두지 않는다.** 작성자와 커미터는 사용자 기본 명의로 두고,
  에이전트는 `Co-Authored-By` 로만 적는다 (Codex 는 `Codex <noreply@openai.com>`,
  Claude 는 `noreply@anthropic.com`). GitHub Contributors 에는 icurfer, claude, codex 셋만 나와야 한다.
  `openai-codex[bot]` 같은 봇 계정이 보이면 트레일러를 지우지 말고 봇 이메일로 작성된 커밋을 찾는다:
  `git log --all --format='%h %ae %ce' | grep -F '[bot]'`. 걸린 커밋의 작성자만 사용자 명의로 고친다
  (이력 재작성과 force push 는 사전 확인). 이미 올라갔던 커밋은 GitHub 에 남아 목록이 갱신되지
  않을 수 있고, 그때는 GitHub Support 에 정리를 요청한다.
  (why: 2026-12-08 봇 표시의 원인을 공동 작성자 트레일러로 잘못 짚어 24개를 지웠다가 되돌렸다.
  `noreply@openai.com` 은 `codex` 계정에 연결된다. 봇 표시는 2026-10-11 봇 이메일로 작성돼
  올라갔던 커밋 `64e83a9` 하나에서 왔고, 이력에서 뺀 뒤에도 GitHub 에 남아 있었다.)

## 공개 범위

- 이 프로젝트는 `personal`이다. `harness/`와 `docs/requirements`, `docs/spec`, `docs/scope`, `docs/deferred`, `docs/done`은 로컬에 보존하고 Git에 올리지 않는다.
- `scripts/configure-sharing.sh personal`로 로컬 제외를 설정한다. 새 클론에도 `.gitignore`의 프로젝트 제외 정책이 적용된다. 강제 추가하지 않는다.
- 사용자 안내·릴리스 정책·공개 변경 내역·검토한 요약은 공개할 수 있다. 일반 push 요청은 개인 기록 공개 허가가 아니다.
- 공유 전환은 사용자 명시 지시와 실제 내용 검토가 필요하다. 기존 이력은 재작성하지 않는다. 공개 범위 게이트는 재추적을 차단한다.

## 작업 하네스

- 하네스는 로컬 도구다. 설치된 `harness/config/profile.json`은 개발용(`development`)이다. Node.js 18+와 Git이 필요하며 npm 설치는 없다. 새 클론은 `docs/README.md`의 개인용 설치 절차를 따른다.
- 새 작업은 `.claude/commands/praxis-task.md` 절차로 `task init → check → validate → status`를 사용한다. Codex는 `.agents/skills/praxis-task/SKILL.md`를 진입점으로 쓴다.
- 큰 변경은 기존 spec/scope 문서를 `--plan`으로 연결한다. 설정은 `harness/config/project.json`, 개인 기록은 Git에서 제외한 `harness/.state/`에 둔다.
- 검증 전 의도한 파일만 검토해 stage한다. 공개 파일의 인덱스와 검사 대상 차이, 빈 검사, 실패, 시간 초과는 통과가 아니다. 로컬 하네스와 계획은 추적 여부와 별개로 검증 지문에 포함된다.
- 파일·인덱스·HEAD가 바뀌면 이전 결과는 만료된다. 커밋 뒤에도 현재 상태 검증이 필요하면 다시 validate한다.
- 하네스는 로컬 검증 도구이며 자동 커밋·배포 도구가 아니다. 버전 정책과 기존 GitHub CI의 패키지 빌드·업로드를 유지한다. 단위 검사를 GUI E2E로 보고하지 않는다.

## 자동 게이트
위 규칙 중 기계로 검사 가능한 것은 커밋 시점에 강제된다:
`.githooks/pre-commit` → `scripts/check-conventions.sh`.

| 게이트 | 막는 것 |
|---|---|
| 공개 범위 | 개인용 하네스·개발 기록 재추적, 실행 상태 기록 추가 |
| A | 필수 지침·버전 파일 누락, 새 설치 바이너리를 Git에 추가함 |
| B | 제품 버전 형식 위반; 일반 코드 변경에는 버전 증가를 요구하지 않음 |
| C | 비밀값·금칙 패턴 (키, 토큰, 개인키) |
| D | 릴리스 검사: 태그·version·변경 내역·검증 기록·패키지 버전 불일치 |
| E | `CLAUDE.md` ↔ `AGENTS.md` 공통 지침 블록 불일치 |
| F | 한자·금칙어 |

클론마다 한 번: `bash scripts/install-hooks.sh`. 긴급 우회: `git commit --no-verify`.
**회고에서 기계로 검사 가능한 규칙이 나오면 이 문서에 문장을 더하지 말고 그 스크립트에 게이트를 더한다.**
<!-- praxis:shared:end -->

## 새 규칙을 어느 층에 둘 것인가 (라우팅)
기계적일수록, 자주 발동해야 할수록 **더 단단한 층**에 둔다:
- **커밋 시점에 검사 가능** → `scripts/check-conventions.sh` 게이트
- **에이전트의 도구 사용 중 발동**(차단·수정·반응) → `.claude/settings.json` 훅(PreToolUse/PostToolUse)
- **반복되는 여러 단계 절차** → `.claude/skills/` 스킬
- **떠올려야 할 지속적 사실** → `.claude/memory/`
- **항상 켜둬야 할 판단 규칙** → 이 문서의 한 줄
좁은 규칙을 항상 로드되는 층에 두지 않는다 — 무관한 모든 세션에 세금을 매긴다.

## 메모리
`.claude/memory/` 는 세션을 넘는 공유 메모리다(파일 하나에 사실 하나, `MEMORY.md` 가 색인).
지속적인 사실만 저장하고 대화의 부스러기는 넣지 않는다. 클론마다 한 번
`bash scripts/setup-claude-memory.sh` 를 실행하면 git 으로 버전 관리되며 매 세션 로드된다.
`(STARTER RULE …)` 표시가 붙은 것은 기본 제공 규칙이니 맞으면 남기고 아니면 지운다.
이 체계는 자라야 하지만 자란 만큼 정리돼야 한다 — 주기적으로 `/praxis-review`
(또는 `bash scripts/praxis-review.sh`)로 낡은 규칙과 죽은 게이트를 쳐낸다.
