# Talk Demo

카카오톡과 비슷한 화면으로 민원 핑퐁 종결자를 체험하는 **독립 로컬 데모**입니다. 카카오 공식 서비스나 실제 카카오톡 연동이 아닙니다.

| 항목 | 내용 |
|---|---|
| 기본 실행 | API 없이 로컬 예시 답변 제공 |
| 화면 | PC 채팅·모바일 전환, 말풍선, 시간, 입력 중 표시 |
| 기능 | 예시 질문, 이모지, 대화 검색, 원문 복사, 대화 저장, 새 대화, 글자 확대 |
| 서버 | Python 3.10 이상, 표준 라이브러리만 사용 |
| 외부 요청 | demo 모드에서는 없음 |
| 판정·법령 | 기본 데모에서는 실제 판정과 법령 검색을 수행하지 않음 |

![PC 채팅 화면](docs/screenshots/desktop.jpg)

## 실행

**`시작.cmd`를 더블클릭**하면 8765 포트로 서버를 켜고 브라우저를 엽니다. 이미 실행 중이면 기존 서버를 사용합니다. 서버 창을 닫거나 Ctrl+C를 누르면 종료됩니다. Python 3.10 이상이 설치되어 있어야 합니다.

터미널에서 직접 실행하려면:

```powershell
cd C:\Talk_demo
python server.py
```

브라우저에서 **http://127.0.0.1:8765/** 를 엽니다. 다른 포트는 `python server.py --port 8766`으로 지정합니다. 종료는 Ctrl+C입니다. 127.0.0.1에만 열리므로 다른 PC에서는 접근할 수 없습니다.

예시 질문을 누르면 입력창에 문장이 들어갑니다. 전송 버튼 또는 Enter로 보냅니다. Shift+Enter는 줄바꿈입니다. 질문과 답변은 메모리에만 남고 새로고침하면 지워집니다. ‘대화 저장’을 누르면 사용자가 텍스트 파일을 내려받습니다.

## API 설정 모듈

| 파일 | 역할 | Git |
|---|---|---|
| `config/agent.example.json` | 값이 비어 있는 설정 견본 | 포함 |
| `config/agent.local.json` | 이 PC의 실행 모드·주소·API 키 | **제외** |
| `backend/config.py` | JSON 검증·읽기·저장 | 포함 |
| `backend/agent.py` | 배포 API 요청·응답·세션 처리 | 포함 |
| `backend/demo.py` | 화면 체험용 예시 응답 | 포함 |

기본 설정 파일이 없어도 demo 모드로 동작합니다. 화면 오른쪽 위 ‘연결 설정’에서 저장하면 비공개 로컬 JSON이 생성됩니다. 키는 이 파일에 평문으로 저장되므로 개인 PC에서 관리하고 공유하거나 업로드하지 않습니다. 서버는 키를 브라우저에 다시 돌려주거나 로그에 기록하지 않습니다.

나중에 배포한 에이전트를 연결할 때는 설정 화면에 운영 엔드포인트와 API 키를 넣고 실제 API 모드를 선택합니다. 설정 파일을 직접 준비하려면:

```powershell
Copy-Item config/agent.example.json config/agent.local.json
notepad config/agent.local.json
```

`mode`를 `live`로 변경하고 `endpoint`, `api_key`를 채웁니다. 이미 파일이 있으면 덮어쓰지 말고 편집합니다. HTTPS `/agent/v1/run`에 `x-api-key`, `input_value`, `session_id`를 전달합니다. 빌더 설정과 릴리즈는 변경하지 않습니다. 실제 연결이 실패하면 예시 답변으로 대체하지 않습니다.

**현재 실제 배포 API 연동은 검증 전입니다.** 검수·배포 완료 후 인증, 응답 형식, 후속 대화를 확인해야 합니다.

## 검사

```powershell
python -m unittest discover -s tests -v
node --check app/app.js
git check-ignore config/agent.local.json
```

## 구성

```text
app/          브라우저 화면·글꼴·아바타
backend/      로컬 서버·API 어댑터·설정·예시 응답
config/       공개 견본과 비공개 로컬 설정
tests/        설정·응답·로컬 HTTP 테스트
시작.cmd      Windows 더블클릭 실행
launch.py     브라우저 열기·기존 서버 재사용
server.py     터미널 실행 진입점
```

## 사용한 자료

UI와 아바타는 이 데모용으로 작성했습니다. 카카오톡의 시각적 구성을 참고했으며 카카오 로고·스크린샷·제품 코드는 포함하지 않습니다. Pretendard 글꼴은 SIL Open Font License 1.1로 배포되며 라이선스는 `app/fonts/OFL.txt`에 있습니다.
