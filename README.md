# plms2Calendar

POSTECH PLMS(Moodle) 과제 마감일을 Google Calendar에 자동으로 동기화하는 프로그램.

## 동작 방식

1. Playwright 헤드리스 브라우저로 PLMS SSO 로그인 (ECDH+SEED 암호화 처리)
2. Moodle AJAX API로 캘린더 과제 이벤트 수집 (현재 월 + 2개월)
3. Google Calendar API로 중복 없이 이벤트 생성
4. macOS/Windows에서 6시간마다 자동 실행

## 사전 준비

### 1. Google Cloud Console 설정 (최초 1회)

1. [Google Cloud Console](https://console.cloud.google.com/) 접속
2. 새 프로젝트 생성 (예: `plms2calendar`)
3. **API 및 서비스 → 라이브러리** → `Google Calendar API` 활성화
4. **API 및 서비스 → OAuth 동의 화면** 설정:
   - 사용자 유형: 외부(External)
   - 앱 이름: `PLMS Calendar Sync`
   - 테스트 사용자에 본인 Gmail 주소 추가
   - 범위(Scope) 추가: `https://www.googleapis.com/auth/calendar`
5. **API 및 서비스 → 사용자 인증 정보 → 사용자 인증 정보 만들기 → OAuth 2.0 클라이언트 ID**:
   - 애플리케이션 유형: **데스크톱 앱**
6. JSON 다운로드 → `credentials/client_secret.json` 으로 저장

### 2. PLMS 계정 정보 설정

.env 파일에 POSTECH ID/PW 입력
- .env.example 참고

## 설치 및 실행

### macOS

```bash
bash setup/setup_macos.sh
```

스크립트가 자동으로:
- 가상환경 생성 및 의존성 설치
- Playwright Chromium 설치
- Google OAuth2 인증 (브라우저 열림)
- launchd 서비스 등록 (6시간마다 자동 실행)

### Windows

관리자 권한 PowerShell에서:

```powershell
.\setup\setup_windows.ps1
```

스크립트가 자동으로:
- 가상환경 생성 및 의존성 설치
- Google OAuth2 인증
- 작업 스케줄러 등록 (6시간마다 자동 실행)

### 수동 설치 (공통)

```bash
python3 -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows:
.venv\Scripts\activate

pip install -r requirements.txt
playwright install chromium

# 1회 실행 (Google 인증 포함)
python main.py
```

## 수동 실행

```bash
# 한 번만 동기화
python main.py

# 데몬 모드 (Ctrl+C로 종료)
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

- PLMS 계정 정보는 `.env` 파일에만 저장
- 코드에 인증 정보 하드코딩 없음

## 로그 (macOS)

```bash
tail -f /tmp/plms2calendar.log   # 출력
tail -f /tmp/plms2calendar.err   # 오류
```

## 서비스 관리 (macOS)

```bash
# 지금 즉시 실행
launchctl start com.plms2calendar.sync

# 서비스 중지/제거
launchctl unload ~/Library/LaunchAgents/com.plms2calendar.sync.plist

# 서비스 재시작
launchctl unload ~/Library/LaunchAgents/com.plms2calendar.sync.plist
launchctl load ~/Library/LaunchAgents/com.plms2calendar.sync.plist
```

## 서비스 관리 (Windows)

```powershell
# 지금 즉시 실행
Start-ScheduledTask -TaskName "plms2Calendar"

# 작업 제거
Unregister-ScheduledTask -TaskName "plms2Calendar"
```
