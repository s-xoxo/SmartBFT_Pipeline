# fix/follower-rejoin — sync 하는 동안 도착한 메시지를 다음 뷰가 이어받는다

- PR: [s-xoxo/SmartBFT#14](https://github.com/s-xoxo/SmartBFT/pull/14), 병합 커밋 `ffd0f2d3` (2026-12-04)
- 브랜치: `fix/follower-rejoin` (base `main` = `e9bb140a`)
- 커밋 1개: `95845960` `pipeline: keep what arrives during a sync for the view that follows`
- 플래그: 새 플래그 없음. `PipelineDepthMax > 1` 에서만 동작한다(기본 1).
- 발견 경위: Fabric 측정에서 재시작한 팔로워가 부하가 이어지는 동안 합의에 다시 들어오지 못했다
  ([1차 4절](../../results/2026-12-03-fabric-first/README.md), [2차 A4](../../results/2026-12-04-fabric-second/README.md)).
  2차에서 baseline 도 같다는 것을 확인했다. upstream 의 한계다.

## 결함: 따라잡기 추격

팔로워가 뷰의 창 밖으로 밀리면 sync 한다. 뷰를 멈추고, 빠진 결정을 가져오고, 마지막 결정 다음 순번에서 새 뷰를 시작한다.
sync 하는 동안에도 나머지 노드는 계속 결정한다. 그 순번들의 pre-prepare, prepare, commit 은 **받을 뷰가 없는 노드에 도착해
버려진다.** 새 뷰는 자기가 시작한 순번의 제안을 영영 받지 못하고, 더 높은 순번의 커밋을 f+1 개 보면 다시 sync 한다.

Fabric 로그에서 잰 값: sync 한 번이 0.4~0.5 s, 그동안 baseline 은 4~10블록, W=4 는 26~38블록이 나간다.
재시작한 orderer 는 90 s 셀이 끝날 때까지 sync 를 55~144번 되풀이했고 합의로는 한 블록도 커밋하지 못했다.

## 수정

컨트롤러가 `MessageBacklog` 를 갖는다(`internal/bft/backlog.go`).

| | 내용 |
|---|---|
| 담는 것 | 이 노드가 팔로워로 받은 현재 뷰의 pre-prepare, prepare, commit. 뷰에 넘기기 **전에** 기록한다 |
| 범위 | 순번 `[low, low+16W)`. `low` 는 아직 전달하지 않은 첫 순번. W=4 면 64개 |
| 슬롯 | 순번마다 pre-prepare 1개(그 뷰의 리더가 보낸 것만, 먼저 온 것), 보낸 노드마다 prepare 1개와 commit 1개 |
| 창 밖 | 위쪽의 pre-prepare 는 창을 밀고, 위쪽의 투표는 버린다. 다른 뷰 번호의 메시지는 버리고, 뷰가 바뀌면 비운다 |
| 꺼내기 | 뷰가 `doPhase` 를 돌 때마다 자기 수용 창에 들어온 순번을 pre-prepare, prepare, commit 순으로 꺼내 방금 도착한 메시지처럼 처리한다 |
| sync 억제 | 수용 창 위, backlog 범위 안의 메시지는 뷰가 최저 순번의 제안을 갖고 있는 동안(전진 중) sync 를 일으키지 않는다 |
| 하트비트 | 리더가 backlog 범위보다 더 앞서 있을 때만 즉시 sync 한다 |

**신뢰.** backlog 의 내용은 네트워크에서 온 메시지와 같은 검사(`processMsg`)를 거친다. 꺼낸 것을 검증하지 못하면 전과 같이 sync 한다.
backlog 가 더하는 것은 메모리뿐이다(순번 64개 × 메시지 2n+1개).

**16W 인 이유.** sync 한 번에 W=4 가 26~38블록 나갔다. 수용 창의 4W(16)로는 모자라고 16W(64)면 한 번의 sync 를 덮는다.
그보다 오래 걸린 sync 뒤에는 한 번 더 sync 하고, 그때는 격차가 작아져 따라붙는다(`TestPipelineFollowerTooFarBehindSyncsAgain`).

## 깊이 1 동일성

`NewMessageBacklog(1)` 은 nil 이고 모든 메서드가 nil 에서 아무 일도 하지 않는다. `catchUpDepth(1) = acceptDepth(1) = 1` 이라
sync 판단과 하트비트 임계값이 그대로다. 메시지 형식과 WAL 레코드는 바뀌지 않는다.
깊이 1 의 같은 추격은 upstream 동작이라 그대로 둔다(baseline 과의 동일성이 규칙이다).

## 테스트

| 테스트 | 확인하는 것 |
|---|---|
| `TestMessageBacklogOffAtDepthOne` | 깊이 1 에서 nil, 모든 메서드가 안전 |
| `TestMessageBacklogHoldsASequence` | 한 순번의 메시지가 pre-prepare, prepare(보낸 노드 순), commit 순으로 나온다 |
| `TestMessageBacklogOneMessagePerSender` | 리더가 아닌 노드의 pre-prepare 거부, 첫 pre-prepare 유지, 보낸 노드마다 투표 1개 |
| `TestMessageBacklogHoldsOneView` | 다른 뷰 번호는 버리고 뷰가 바뀌면 비운다 |
| `TestMessageBacklogWindow` | 창 아래는 버리고, 위쪽 pre-prepare 는 창을 밀고, 위쪽 투표는 버린다 |
| `TestPipelineFollowerRejoinsAfterSync` (통합) | 깊이 4. 노드 4가 8건을 놓쳐 sync 하고, sync 가 멈춰 있는 동안 나머지가 40건을 더 결정한다. sync 가 끝난 뒤 노드 4는 **sync 를 다시 하지 않고** 그 40건과 이후 8건을 합의로 받는다. 네 노드의 기록이 같고 "dropping message" 가 없다 |
| `TestPipelineFollowerTooFarBehindSyncsAgain` (통합) | 그 사이 80건(backlog 64 초과)이면 한 번 더 sync 하고 전부 같은 순서로 전달한다 |

대조: backlog 기록을 끄면 `TestPipelineFollowerRejoinsAfterSync` 가 실패한다("node 4 must decide what was decided during its
synchronization without synchronizing again").

## 게이트

`fix/follower-rejoin` 에서 2026-12-04 실행.

| 게이트 | 결과 |
|---|---|
| `go build ./... && go vet ./...` | ok |
| `golangci-lint run ./...` | 0 issues |
| mockery 재생성 | drift 없음 |
| `go test -count 1 -race ./...` (internal, pkg, examples) | ok |
| `go test ./test/ -count=1` | ok 250.490s |
| `go test -race ./test/ -count=1` | ok 249.820s, DATA RACE 0 |

첫 전체 게이트에서 두 가지가 걸렸다. lint(unparam): 테스트 헬퍼 `backlogCommit` 의 `view` 인자가 항상 0 이었다. 뷰 1 의 commit 을 넣는
검증을 `TestMessageBacklogHoldsOneView` 에 더했다. 단위: `TestFollowerBehindPipelined` 가 깊이 4 에서 17개 뒤처지면 즉시 sync 한다고
기대했다. 하트비트 임계값을 `acceptDepth`(16)에서 `catchUpDepth`(64)로 옮긴 것이 이 PR 의 의도라 기대값을 64/65 경계로 고쳤다.
바뀐 것은 테스트 파일 2개뿐이다. 그 뒤 lint, 단위 `-race`, 통합 스위트를 다시 돌렸고 위 표의 앞 다섯 줄이 그 결과다.
통합 `-race` 는 테스트 파일을 고치기 전 커밋에서 돌린 것이다(`./test` 가 컴파일하는 코드는 같다).

## Fabric 재측정

이미지 `fix`(Fabric `523f5eee5b` + SmartBFT `69c93043`), RTT 20, W=4, 30 s 에 orderer4 를 죽이고 10 s 뒤 재시작, 90 s. [2차 측정 B1](../../results/2026-12-04-fabric-second/README.md).

| 셀 | 부하 | orderer4 sync 줄 수 (수정 전) | orderer4 합의 블록 / 나머지 (수정 전) | 실패 |
|---|---|---|---|---|
| fix-ghost-follower-crash-w4 | backlog 400 | 4 (124) | 4470 / 4470 (1534 / 4930) | 0 |
| fix-rejoin-rate100-w4 | 100 tx/s | 4 (110) | 1625 / 1625 (521 / 1631) | 0 |
| fix-rejoin-rate300-w4-2 | 300 tx/s | 2 (156) | 2714 / 2714 (865 / 2713) | 0 |

재시작한 팔로워가 세 셀 모두 sync 한두 번 뒤 합의에 들어와 끝까지 남는다. 전부하 셀에서 재시작 약 6 s 뒤다.
`fix-rejoin-rate300-w4` 는 측정 중 같은 호스트에서 테스트가 돌아 무효이고 `-2` 로 다시 쟀다.

남은 한계: 팔로워가 계속 느린 경우(편도 100 ms 추가)에는 2회 중 1회 탈락해 돌아오지 못했다. sync 한 번(4~6 s)에
나머지가 보관 범위(64 순번)보다 멀리 가기 때문이다. baseline 도 같은 조건에서 탈락한다. [2차 측정 B4](../../results/2026-12-04-fabric-second/README.md).
