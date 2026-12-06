# 작업 지침

- 카카오톡 스타일의 로컬 UI 데모다. 실제 카카오 서비스가 아니다.
- 빌더와 릴리즈를 수정하지 않는다. demo 모드에서 네트워크 에이전트를 호출하지 않는다.
- API 설정은 config/agent.local.json, 공개 견본은 config/agent.example.json이다.
- API 키와 민원 원문을 로그·Git·화면 캡처에 남기지 않는다.
- 판정 엔진을 구현하지 않는다. 예시 응답에는 데모 표시를 유지한다.
- 외부 패키지는 필수일 때만 추가한다. 서버는 Python 표준 라이브러리를 사용한다.
- 변경 뒤 python -m unittest discover -s tests 와 node --check app/app.js 를 실행한다.
