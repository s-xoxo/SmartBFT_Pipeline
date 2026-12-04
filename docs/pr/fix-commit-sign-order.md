# fix/commit-sign-order — 아래 시퀀스가 prepared 된 뒤에만 커밋에 서명한다

- PR: [s-xoxo/SmartBFT#18](https://github.com/s-xoxo/SmartBFT/pull/18), 병합 커밋 `12c871f7` (2026-12-04)
- 브랜치: `fix/commit-sign-order` (base `main` = `69c93043`)
- 커밋 1개: `8fd34e53` `view: sign a commit only after the lower sequences are prepared`
- 플래그: 새 플래그 없음. `PipelineDepthMax > 1` 에서만 동작이 달라진다(기본 1).
- 발견 경위: [리뷰 03](../notes/review-2026-12-04/03-viewchange-safety.md)의 4a. 코드에서 읽은 것을 이 PR 의 테스트로 실행해 확인했다.

## 결함

파이프라인에서 노드는 시퀀스 k 가 prepare 정족수를 얻으면 아래 시퀀스의 상태와 무관하게 k 의 커밋에 서명했다.
뷰 체인지는 진행 중이던 제안을 접두부로만 넘긴다. 합의할 수 없는 첫 시퀀스에서 멈추고 그 위는 버린다(`CheckInFlightPrefix`).
그래서 다음이 가능했다.

1. 시퀀스 1 의 prepare 가 유실되어 어느 노드도 1 을 prepared 하지 못한다.
2. 시퀀스 2 는 prepared 되고 세 노드가 2 의 커밋에 서명한다(커밋 정족수).
3. 뷰 체인지가 시퀀스 1 에서 멈추고 2 를 버린다.
4. 새 뷰가 시퀀스 2 에 다른 제안을 내고 그것도 커밋 정족수를 얻는다.

한 시퀀스에 커밋 정족수를 가진 제안이 둘이 된다. `main` 에서 `TestCommitQuorumIsNotDiscardedByViewChange` 가 이 상태로 끝난다
(`sequence 2 has 2 proposals with a quorum of commit signatures`). 이 테스트에서 배달은 갈리지 않는다. 배달이 갈리려면
순서대로만 배달하는 규칙을 넘어야 하고(비잔틴 노드가 마지막 결정을 높여 보고하는 경로), 그 경로는 실행으로 재현하지 못했다.

깊이 1 에는 아래 시퀀스가 없어서 생기지 않는다. 파이프라인이 만든 결함이다.

## 수정

뷰는 창 안에서 자기보다 낮은 시퀀스가 모두 prepared 된 뒤에만 그 시퀀스의 prepare 를 처리한다(`stepWindow`).
따라서 k 의 커밋 서명은 이 노드에서 1..k-1 이 prepared 된 뒤에만 나간다. k 가 커밋 정족수를 얻었다면 정족수의 노드가
k 아래 진행 중인 시퀀스를 모두 prepared 한 것이고, 뷰 체인지의 접두부 규칙이 k 를 넘기는 데 필요한 조건이 이것이다.

기다리는 시퀀스의 prepare 는 큐에 남고, 아래 시퀀스가 prepared 되는 같은 패스에서 처리된다. prepare 를 보내는 시점과
pre-prepare 처리는 바뀌지 않는다.

## 깊이 1 동일성

깊이 1 의 창에는 시퀀스가 하나라 조건이 항상 참이다. 메시지 형식과 WAL 레코드는 바뀌지 않는다.

## 테스트

| 테스트 | 확인하는 것 |
|---|---|
| `TestViewCommitWaitsForLowerSequences` (단위) | 시퀀스 2 의 prepare 정족수가 먼저 와도 1 이 prepared 되기 전에는 2 의 커밋을 보내지 않고, 1 이 prepared 되면 같은 패스에서 보낸다 |
| `TestViewInOrderDeliver` (단위, 수정) | 새 순서에서도 배달은 순서대로다 |
| `TestCommitQuorumIsNotDiscardedByViewChange` (통합, 4노드 W=4) | 시퀀스 1 의 prepare 를 유실시키고 리더를 끊는다. 뷰 체인지 전에는 시퀀스 2 에 커밋 정족수가 없고, 뒤에는 시퀀스마다 커밋 정족수를 가진 제안이 하나다. `main` 에서는 실패한다 |

통합 테스트는 리더의 연결을 끊어 뷰 체인지를 일으킨다. 리더의 하트비트만 멈추면 뷰 체인지가 일어나지 않는다. 리더가 열린
pre-prepare 를 하트비트 주기로 다시 보내고 팔로워가 그것을 하트비트로 세기 때문이다.

## 처리량

`bench/cmd/trend`, W ∈ {1, 4, 8} × RTT ∈ {0, 50, 100 ms}, 셀당 10 s, `main` 과 번갈아 2회씩.
수정/main 처리량 비율은 0.998~1.016 으로 같은 코드의 회차 간 차이(최대 3 %)보다 작다
([결과](../../results/2026-12-04-commit-order/README.md)). 장애가 없는 측정이고, prepare 가 순서대로 오지 않는 조건의 비용은 재지 않았다.

## 게이트

`fix/commit-sign-order` 에서 2026-12-04 실행.

| 게이트 | 결과 |
|---|---|
| `go build ./... && go vet ./...` | ok |
| `golangci-lint run ./...` | 0 issues (아래 참고) |
| mockery 재생성 | drift 없음 |
| `go test -count 1 -race ./...` (internal, pkg, examples) | ok |
| `go test ./test/ -count=1` | ok 255.287s |
| `go test -race ./test/ -count=1` | ok |

첫 lint 에서 새 통합 테스트의 단언 메시지 1건이 걸렸다(testifylint, `fmt.Sprintf` 불필요). 그 한 줄만 고친 뒤 lint, vet 과
그 테스트만 다시 돌렸다. 나머지 게이트는 고치기 전 트리에서 돈 결과다. 전체 게이트는 이 브랜치 위에 올리는 다음 PR
(`fix/inflight-evidence`)에서 다시 돈다.

## 남은 것

- 배달이 갈리는 경로(비잔틴 노드의 마지막 결정 보고)는 실행으로 재현하지 못했다.
- 같은 뷰 번호로 뷰가 다시 시작될 때 증거가 사라지는 문제(C1, C2)와 넘겨받은 제안에 서명하고 기록하지 않는 문제(C3)는
  이 PR 이 고치지 않는다. 다음 PR 에서 다룬다.
