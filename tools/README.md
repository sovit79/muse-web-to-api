# tools/

브리지를 만들면서 `drv.py`로 한 단계씩 실행한 스니펫 기록이다.

```bash
venv/bin/python drv.py tools/s10.py     # 스니펫은 page, ctx, shot(), text()를 이미 갖고 시작한다
```

번호 순서가 곧 작업 순서다.

| 파일 | 확인한 것 |
| --- | --- |
| `s1`~`s3b` | 로그인 화면 구조, 이메일 제출, 6자리 코드 입력 |
| `s4`~`s6` | 계정 선택 → 홈 진입, 쿠키 저장 |
| `s7`~`s9` | 작성창(`textarea[aria-label="Message"]`) 선택자, 전송, 응답 노드 관찰 |
| `s10`~`s13` | 응답 수집 안정화(`[data-message-id^="assistant-msg-"]`), 스레드 목록·메뉴 |
| `s14`~`s17` | `/thread/new` 사이드챗 생성·재진입, 맥락 없음(`NONE`) 확인 |
| `s18`~`s24` | 스레드 삭제 경로(메뉴 → Delete → 확인), 정리 후 목록 검증 |
| `test_ctx.py`, `test_send.py`, `test_side.py` | 맥락 격리·전송·사이드챗 회귀 확인 |
| `s2.py` | 로그인용. 이메일은 `MUSE_EMAIL` 환경변수로 넘긴다 |

이 파일들은 개발 머신 경로(`/home/sovit/muse-web-to-api`)가 `sys.path`에 박혀 있다.
다른 곳에서 쓰려면 그 줄만 고치면 된다. 브리지 본체(`server.py`, `muse_client.py`)는
`MUSE_DIR` 등 환경변수로 경로를 바꿀 수 있다.
