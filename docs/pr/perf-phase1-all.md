# perf/phase1-all — 로그 인자 지연 평가, 필요한 만큼만 커밋 서명 검증, 브로드캐스트 한 번에 넘기기

- PR: [#21](https://github.com/s-xoxo/SmartBFT/pull/21), 병합 `f0308887`
- 브랜치: `perf/phase1-all` (base `main` = `e40982c6`)
- 커밋: `37fa75ca`(A1), `75b1cb5b`(A2), `4457c43d`(A3)
- 플래그: 새 플래그 없음. 세 변경 모두 항상 적용된다. 파이프라인 깊이와 무관하다.
- 근거와 측정: [phase1-core-optimization.md](../notes/phase1-core-optimization.md)

메시지 형식, 정족수, WAL 레코드, 뷰 체인지 규칙은 바뀌지 않는다. 노드가 보내는 메시지의 종류·수·순서도 같다.

## 변경

| | 전 | 후 |
|---|---|---|
| A1 | `View.processMsg`, `handlePrevSeqMessage`, `ViewChanger`, `Controller` 가 디버그 로그의 인자로 `MsgToString(m)` 을 먼저 계산한다. 로그 레벨이 디버그가 아니어도 메시지마다 문자열을 만든다 | `msgStringer{m}`(`fmt.Stringer`)를 인자로 넘긴다. 문자열은 로그가 실제로 쓰일 때만 만들어진다. 출력되는 글자는 같다 |
| A2 | 슬롯에 도착한 커밋마다 고루틴을 띄워 서명을 검증한다. 정족수를 채운 뒤에 온 것도 검증한다 | 슬롯이 아직 필요한 수(`Quorum-1` − 모은 서명 − 검증 중)만큼만 검증을 시작한다. 검증에 실패하면 결과가 뷰 고루틴으로 돌아와 대기 중인 다음 커밋을 검증한다. 다이제스트 비교는 뷰 고루틴에서 먼저 한다 |
| A3 | `Controller.BroadcastConsensus` 가 노드마다 `Comm.SendConsensus` 를 부른다. 애플리케이션은 같은 메시지를 N−1 번 인코딩한다 | `Comm` 이 선택 인터페이스 `api.ConsensusBroadcaster` 를 구현하면 `SendConsensusToAll(targets, m)` 을 한 번 부른다. 구현하지 않으면 전과 같다 |

## 안전성

- **A1**: 로그 인자를 문자열로 만드는 일을 로거에게 넘길 뿐이다. 합의 상태를 읽거나 쓰지 않는다.
- **A2**: 결정에 쓰이는 서명은 전과 같이 모두 `VerifyConsenterSig` 를 통과한 것이고 수는 `Quorum-1` 이다. 검증하지 않은 서명은
  결정·WAL·뷰 체인지 어디에도 들어가지 않는다. 유효하지 않은 서명이 섞이면 그만큼 다음 커밋을 검증하므로, 유효한 커밋이
  `Quorum-1` 개 도착하면 슬롯은 결정된다(전과 같은 조건). 뷰가 끝나면 검증 고루틴은 `abortChan` 으로 끝난다.
- **A3**: 대상 목록은 전과 같은 순서의 `NodesList`(자기 제외)다. 인터페이스 계약은 "노드마다 `SendConsensus` 를 그 순서로 부른
  것과 같은 효과" 다. 구현하지 않는 `Comm` 은 영향이 없다.

## 테스트

| 테스트 | 확인하는 것 |
|---|---|
| `TestMsgStringerPrintsWhatMsgToStringPrints` (단위) | 모든 메시지 종류에서 출력이 `MsgToString` 과 같다 |
| `TestProcessMessagesDefersMessageFormatting`, `TestMsgStringerCostsNothingBelowDebug` (단위) | 디버그가 아니면 문자열을 만들지 않는다(할당 0) |
| `TestViewVerifiesOnlyTheCommitsItNeeds` (단위) | 커밋이 더 와도 `Quorum-1` 번만 검증한다 |
| `TestViewReplacesAnInvalidCommit`, `TestViewTakesALateCommitAfterAnInvalidOne` (단위) | 서명이 틀린 커밋이 있으면 다음 커밋(이미 왔든 나중에 오든)을 검증해 결정한다 |
| `TestViewSkipsACommitOfAnotherDigest`, `TestViewIgnoresResultOfAnotherSlot` (단위) | 다이제스트가 다른 커밋은 검증하지 않는다. 다른 슬롯의 검증 결과는 버린다 |
| `TestCommitVerificationEndsWithTheView` (단위) | 뷰가 끝나면 검증 고루틴이 남지 않는다 |
| `TestControllerBroadcast` (단위) | 인터페이스가 있으면 한 번, 없으면 노드마다 부른다. 대상과 순서가 같다 |
| `TestBroadcastInOneCall` (통합) | 4노드 클러스터가 깊이 1 과 4 에서 `SendConsensusToAll` 경로로 합의한다 |

`BenchmarkDebugfMessageBelowDebug`(메시지 하나, 디버그 꺼짐): 미리 만들면 5569 ns, 33 allocs. 넘기기만 하면 28 ns, 0 allocs.

## 측정 (Fabric, 추적 빌드, 조건마다 2회)

| | N=4 | N=8 | N=16 |
|---|---|---|---|
| 슬롯당 커밋 서명 검증 (A2) | 2.5 → 2 | 6.0 → 5 | 12.3 → 10 |
| 메시지당 인코딩 (A3, Fabric 쪽 구현 포함) | 1 → 0.38 | 1 → 0.19 | 1 → 0.11~0.14 |
| 블록당 할당 객체 수 (전체 적용) | −4.5 % | −10~12 % | −18~21 % |

TPS 와 블록당 CPU 는 반복 간 범위 안이라 개선도 악화도 확인되지 않았다. 자세한 표는 위 보고서.

## 게이트

`perf/phase1-all`(`4457c43d`) 에서 2026-12-08 실행.

| 게이트 | 결과 |
|---|---|
| `go build ./... && go vet ./...` | ok |
| `golangci-lint run ./...` | 0 issues |
| mockery 재생성 | drift 없음 |
| `go test -count 1 -race ./...` (internal, pkg, examples) | ok |
| `go test ./test/ -count=1` | ok 265.955s |
| `go test -race ./test/ -count=1` | ok 276.861s |
