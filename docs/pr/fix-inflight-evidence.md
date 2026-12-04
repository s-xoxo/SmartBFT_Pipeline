# fix/inflight-evidence — sync 뒤에도 진행 중이던 제안의 증거를 지킨다

- PR: [s-xoxo/SmartBFT#19](https://github.com/s-xoxo/SmartBFT/pull/19), 병합 커밋 `9a5d5275` (2026-12-04)
- 브랜치: `fix/inflight-evidence` (base `main` = `12c871f7`)
- 커밋 1개: `08dfe1f4` `bft: keep the evidence of proposals in flight across a sync`
- 플래그: 새 플래그 없음. `PipelineDepthMax > 1` 에서만 동작이 달라진다(기본 1).
- 발견 경위: [리뷰 03](../notes/review-2026-12-04/03-viewchange-safety.md)의 C1, C2, C3. C1 은 이 PR 의 통합 테스트로 실행해 확인했다.
  C2, C3 은 단위 테스트와 [모델 검사](../../model/README.md)로 확인했다.

## 결함

뷰 체인지는 노드가 보고한 "진행 중이던 제안"(`InFlightData`)으로 무엇을 다음 뷰로 넘길지 정한다. 노드가 커밋에 서명한
제안은 이 기록에 prepared 로 남아 있어야 한다. 세 경로에서 그 기록이 사라지거나 만들어지지 않았다.

| | 경로 | 결과 |
|---|---|---|
| C1 | sync 가 아래 시퀀스를 배달하고 같은 번호로 뷰를 다시 시작할 때 새 low 위의 기록을 모두 지운다(`clearAbove`). 포크에서 생긴 것 | 커밋에 서명한 시퀀스를 다음 뷰 체인지에 보고하지 않는다. 리더라면 그 시퀀스에 다른 제안을 낸다 |
| C2 | 같은 번호로 다시 시작한 뷰는 슬롯이 비어 있어, 같은 시퀀스의 다른 pre-prepare 를 받아들이고 prepared 기록을 덮어쓴다 | 한 뷰의 한 시퀀스에서 두 제안의 커밋에 서명할 수 있다 |
| C3 | 뷰 체인지가 넘긴 제안의 커밋에 서명할 때(`commitInFlightProposal`) prepared 로 기록하지 않는다 | 그 서명 뒤에 또 뷰 체인지가 나면 서명한 제안을 보고하지 않는다 |

C2 와 C3 은 깊이 1 에도 있다(물려받은 것). 깊이 1 에서는 고치지 않았다. 아래 "남은 것" 참고.

## 수정 (깊이 2 이상에서만)

- 같은 제안을 다시 저장해도 prepared 표시를 지우지 않는다. 기록에 제안 레코드와 커밋 메시지를 함께 둔다.
- sync 경로의 `changeView` 는 새 low 위를 지우지 않는다. NewView 를 받은 경로에서만 지운다(뷰 체인지가 버리기로 한 접미부).
- 같은 번호, 같은 리더로 다시 시작하는 뷰는 `InFlightData` 에서 슬롯을 넘겨받는다(WAL 복원과 같은 방식). 리더는 넘겨받은
  제안의 요청을 예약해 다시 제안하지 않는다.
- 뷰는 같은 뷰, 같은 시퀀스의 두 번째 제안을 거부하고 리더를 신고한다. 깊이 2 이상에서는 리더 순환이 금지되어
  (뷰, 시퀀스)마다 정당한 제안이 하나뿐이다.
- 넘겨받은 제안의 커밋에 서명하기 전에 prepared 로 기록한다.

지우지 않고 두는 쪽을 골랐다. 낡은 기록은 뷰 체인지를 한 번 더 돌게 할 수는 있어도(생존성) 두 제안이 정족수를 얻게 하지는
않는다. 지우는 쪽은 안전성을 깬다. 낡은 기록은 배달, 더 높은 뷰의 pre-prepare, 다음 NewView 에서 정리된다.

## 깊이 1 동일성

모든 변경이 `EffectivePipelineDepth() > 1` 조건 안에 있다. 깊이 1 에서는 sync 뒤 `clearAbove` 가 전과 같이 돌고, 넘겨받기와
거부, 기록이 일어나지 않는다. 단위 테스트의 깊이 1 하위 테스트가 이를 확인한다. 메시지 형식과 WAL 레코드는 바뀌지 않는다.

## 테스트

| 테스트 | 확인하는 것 |
|---|---|
| `TestSyncKeepsInFlightEvidence` (통합, 4노드 W=3) | 세 제안이 prepared, 1 만 세 노드가 결정. 커밋을 못 받은 노드 4 가 sync 로 1 을 받고 뷰를 다시 시작한다. 2, 3 을 넘겨받고, 이어지는 뷰 체인지에서 둘을 보고하고, 네 노드가 같은 순서로 배달한다. sync 경로가 기록을 지우게 되돌리면 실패한다 |
| `TestInFlightClearedAfterSyncAndViewChange` (단위, 수정) | sync 뒤에는 low 위가 남고, NewView 뒤에는 지워진다. 깊이 1 은 전과 같다 |
| `TestInFlightKeepsEvidenceOfTheSameProposal`, `TestInFlightConflicts`, `TestInFlightRestartSlots` (단위) | 기록의 보존, 충돌 판정, 넘겨줄 슬롯 |
| `TestProposerTakesOverInFlight` (단위) | 같은 뷰로 다시 시작할 때만 넘겨받는다(첫 뷰, 다른 뷰, 결정 수가 다를 때, 깊이 1 은 아님) |
| `TestViewRefusesSecondProposalOfItsView` (단위) | 깊이 2 는 두 번째 제안을 거부하고 기록을 지킨다. 같은 제안은 받는다. 깊이 1 은 전과 같다 |
| `TestViewFollowerRecognisesRestoredPrePrepare`, `TestControllerReservesTakenOverProposals`, `TestViewChangerRecordsCarriedCommit` (단위) | 리더의 재전송 인식, 요청 예약, 넘겨받은 제안의 기록 |

## 게이트

`fix/inflight-evidence` 에서 2026-12-04 실행. PR #18 의 변경을 포함한 트리다.

| 게이트 | 결과 |
|---|---|
| `go build ./... && go vet ./...` | ok |
| `golangci-lint run ./...` | 0 issues |
| mockery 재생성 | drift 없음 |
| `go test -count 1 -race ./...` (internal, pkg, examples) | ok |
| `go test ./test/ -count=1` | ok 269.626s |
| `go test -race ./test/ -count=1` | ok 266.464s |

## 남은 것

- C3 의 기록은 메모리에만 있다. 넘겨받은 제안의 커밋에 서명한 직후 노드가 죽으면 사라진다.
- sync 뒤에 남긴 낡은 prepared 기록은 다음 뷰 체인지에서 합의를 막을 수 있다(`CheckInFlightPrefix` 가 `ok=false`). 안전성
  문제는 아니고 뷰 체인지가 한 번 더 돈다.
- 깊이 1 의 C2, C3 은 그대로다. baseline 과 같은 동작을 유지하기 위해 고치지 않았다. upstream 은 #744~#811 에서 이 부분을
  다시 설계했고, 그 동기화 PR(#17)은 아직 병합하지 않았다.
- 모델 검사는 새 뷰의 리더가 비잔틴이고 노드마다 다른 NewView 를 보낼 때 깊이 1 에서도 위반을 찾는다(물려받은 것, 이 PR 로
  고쳐지지 않는다). [모델 검사 결과](../../model/README.md) 참고.
