# plms2Calendar

POSTECH PLMS 과제 마감일을 Google Calendar에 자동으로 동기화하는 프로그램.

## 동작 방식

1. Playwright 헤드리스 브라우저로 PLMS SSO 로그인
2. Moodle AJAX API로 캘린더 과제 이벤트 수집 (현재 월 + 2개월)
3. Google Calendar API로 중복 없이 이벤트 생성
4. macOS/Windows에서 6시간마다 자동 실행

## 사전 준비

### 1. Google Cloud 설정 (최초 1회)

1. [Google Cloud Console](https://console.cloud.google.com/) 접속 후 새 프로젝트 생성

2. **API 및 서비스 → 라이브러리** → `Google Calendar API` 검색 후 활성화

3. **OAuth 동의 화면** 설정:
   - 사용자 유형: **외부(External)**
   - 앱 이름: 아무거나 (예: `PLMS Sync`)
   - 테스트 사용자: 본인 Gmail 주소 추가
   - 범위(Scope): `Google Calendar API` → `.../auth/calendar` 추가

4. **사용자 인증 정보 → 사용자 인증 정보 만들기 → OAuth 2.0 클라이언트 ID**:
   - 애플리케이션 유형: **데스크톱 앱**
   - 이름: 아무거나

5. 생성 후 **JSON 다운로드** → 프로젝트 폴더의 `credentials/client_secret.json`으로 저장

### 2. PLMS 계정 정보

`.env.example`을 복사해서 `.env` 파일 생성 후 입력:

```
POSTECH_ID=학번
POSTECH_PW=비밀번호
```

## 설치

### macOS

```bash
bash setup/setup_macos.sh
```

### Windows (관리자 PowerShell)

```powershell
.\setup\setup_windows.ps1
```

스크립트가 자동으로:
- Python 가상환경 생성 및 의존성 설치
- Playwright Chromium 설치
- Google Calendar 브라우저 인증 (최초 1회, "허용" 클릭)
- OS 자동실행 서비스 등록 (6시간마다)

## 수동 실행

```bash
# 가상환경 활성화
source .venv/bin/activate        # macOS
.venv\Scripts\activate           # Windows

# 지금 바로 동기화
python main.py

# 6시간마다 자동 실행 (터미널 유지)
python scheduler.py
```

## 환경변수 (.env)

| 변수 | 설명 | 기본값 |
|------|------|--------|
| `POSTECH_ID` | POSTECH 학번/아이디 | 필수 |
| `POSTECH_PW` | POSTECH 비밀번호 | 필수 |
| `GOOGLE_CALENDAR_ID` | 대상 캘린더 ID | `primary` |
| `SYNC_INTERVAL_HOURS` | 동기화 주기(시간) | `6` |
| `MONTHS_AHEAD` | 몇 개월 앞까지 조회 | `2` |

## 보안

- PLMS 비밀번호 → `.env` (git 제외)
- Google OAuth 토큰 → `credentials/token.json` (git 제외)
- Google OAuth 클라이언트 키 → `credentials/client_secret.json` (git 제외)
- 코드 어디에도 비밀번호 하드코딩 없음

## 서비스 관리

### macOS

```bash
launchctl start com.plms2calendar.sync                                       # 즉시 실행
launchctl unload ~/Library/LaunchAgents/com.plms2calendar.sync.plist        # 중지
```

### Windows

```powershell
Start-ScheduledTask -TaskName "plms2Calendar"       # 즉시 실행
Unregister-ScheduledTask -TaskName "plms2Calendar"  # 제거
```

## 로그 (macOS)

```bash
tail -f /tmp/plms2calendar.log   # 실행 로그
tail -f /tmp/plms2calendar.err   # 오류 로그
```
