# upstream 동기화 사전 조사 (2026-12-03)

결론: **이번에는 병합하지 않았다.** 충돌이 프로토콜 핵심 4 파일에 걸친 설계 수준의 겹침이라, 설계 리뷰 없이 기계적으로
풀 수 없다. 아래는 다음 `sync/` 브랜치를 위한 목록이다.

## 차이

- 공통 조상: `32a628d6` (= `baseline` 태그)
- upstream/main `46d5d10f`: 조상 뒤 커밋 32개, 45 파일, +7,523 / −1,213
- 포크 main `f6903d8c`: 조상 뒤 커밋 30개(병합 커밋 제외)

upstream 32개의 주제는 하나다. **뷰 체인지가 넘겨준 제안("carried proposal")을 다음 뷰에서 다루는 방식의 재설계**
(#770 ~ #809): 뷰가 넘겨받은 제안으로 시작, 재시작 뒤 그 뷰에서 복원, 상태 전송 응답에 carried 제안 보고,
떠난 뷰의 기록, 재구성 뒤 뷰 유지. 여기에 프로토콜 버전 필드(`version = 11`, `pkg/types/version.go`)가 더해졌다.

포크의 feat 5(WAL 다중 in-flight 복원)와 feat 6(뷰 체인지 다중 in-flight)이 **같은 문제를 창 W 로 일반화해** 풀었다.
그래서 두 쪽이 같은 함수를 서로 다른 구조로 고쳤다.

## 충돌 목록 (`git merge-tree main upstream/main`)

| 파일 | 충돌 묶음 | 충돌 줄 수 | 성격 |
|---|---|---|---|
| `internal/bft/viewchanger.go` | 2 | 214 | upstream: carried 제안 1건을 새 뷰로. 포크: seq 별 A1/A2/B 접두사 규칙으로 여러 건 |
| `internal/bft/state.go` | 4 | 239 | upstream: 떠난 뷰·carried 기록 복원. 포크: 슬롯별 WAL 레코드와 경계 이후 전부 복원 |
| `internal/bft/view.go` | 6 | 206 | upstream: 뷰가 carried 제안으로 시작. 포크: 슬롯 창, 복원 슬롯 등록 |
| `internal/bft/controller.go` | 3 | 45 | upstream: carried 제안으로 뷰 시작·sync. 포크: 토큰, 배리어, 유효 깊이 |
| `internal/bft/util.go` | 1 | 68 | `ProposalMaker` 필드 |
| `internal/bft/controller_test.go` | 1 | 113 | 테스트 fake |
| `internal/bft/util_test.go` | 1 | 354 | 테스트 |
| `smartbftprotos/messages.pb.go` | 1 | 34 | 생성 파일. proto 를 합친 뒤 `buf generate` |
| `test/wal_truncation_test.go` | 1 | 8 | 사소 |

`smartbftprotos/messages.proto` 는 자동 병합된다(upstream `version = 11`, `carried = 3`. 포크 `repeated in_flight = 6`).
필드 번호는 겹치지 않는다.

## 병합 전에 정해야 할 것

1. **carried 제안과 다중 in-flight 의 관계.** upstream 의 carried 제안은 "뷰가 시작할 때 갖고 있는 제안 1건" 이다.
   포크의 "뷰가 시작할 때 갖고 있는 in-flight 슬롯들"(`RestoredCount`) 의 W=1 특수 경우로 보인다. 병합은
   upstream 구조를 받아들이고 그 위에 슬롯 목록을 얹는 방향이 맞다(W=1 바이트 동일성 기준이 upstream 동작으로 옮겨 간다).
2. **baseline 태그.** upstream 이 뷰 체인지 동작을 바꿨으므로 "W=1 은 baseline 과 같다" 의 기준이 `32a628d6` 에서
   새 upstream 커밋으로 옮겨 가야 한다. 태그는 움직이지 않는 규칙이므로 새 태그(`baseline-2`)가 필요하다.
3. **프로토콜 버전.** upstream 의 `version` 필드가 혼합 배포 거부(포크 feat 6)와 같은 일을 한다. 포크의 거부 로직을
   upstream 버전 협상으로 바꿀 수 있는지 본다.
4. **발견 B.** upstream #810 은 아직 열려 있다. 포크의 `fix/view-start-race`(PR #8)는 유지한다.

## 예상 작업

설계 메모 1건(위 1~3), `sync/upstream-46d5d10f` 브랜치 1개, 전체 게이트, W=1 바이트 동일성 재확인(새 기준),
Fabric 포크 vendor 갱신과 재측정 1회. 하루 이상의 작업으로 본다.
