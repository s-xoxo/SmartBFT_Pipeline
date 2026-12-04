# fix/processed-request-memory — 처리한 요청을 사본이 올 수 있는 시간만큼 기억한다

- PR: [s-xoxo/SmartBFT#16](https://github.com/s-xoxo/SmartBFT/pull/16), 병합 커밋 `69c93043` (2026-12-04)
- 브랜치: `fix/processed-request-memory` (base `main` = `adafcdb5`, PR #14, #15 포함)
- 커밋 1개: `13b97cf9` `pool: remember processed requests for as long as a copy can arrive`
- 플래그: 새 플래그 없음. `PipelineDepthMax > 1` 에서만 동작한다(기본 1).
- 발견 경위: Fabric 에서 느린 팔로워가 있는 W=4 셀의 블록에 트랜잭션이 22~41 % 더 들어 있었다.
  피어 로그의 중복 tx ID 줄 수가 그 초과분과 일치한다(7,179 대 7,232, 7,408 대 7,403.
  [2차 A5](../../results/2026-12-04-fabric-second/README.md)).

## 결함

요청 풀은 이미 뺀 요청이 다시 들어오면 거절한다(`ErrReqAlreadyProcessed`). 그런데 기억하는 것은 최근 1000개뿐이고
5 s 마다 그 수로 줄인다. 뒤처진 팔로워는 다른 노드가 이미 결정한 요청을 아직 풀에 들고 있고, 전달 타임아웃
(`RequestForwardTimeout`, 기본 2 s)이 지나면 리더에게 보낸다. 파이프라인이 내는 처리량(600 tx/s)에서 1000개는 2 s 가 안 된다.
리더는 그 요청을 잊었고, 사본을 새 요청으로 받아 다시 순서화한다.

baseline 은 같은 조건에서 230 tx/s 라 1000개가 2 s 를 덮는다. upstream 의 창이 고정 개수라서, 처리량을 올린 쪽에서 드러난 한계다.

## 수정

`PoolOptions.ProcessedMemory`: 뺀 요청을 기억하는 시간. 최근 1000개는 나이와 무관하게 전처럼 남긴다.
`Consensus` 가 깊이 2 이상에서 `RequestForwardTimeout + RequestComplainTimeout` 으로 준다. 노드는 불만 타임아웃이 지나면
그 요청을 포기하므로(뷰 체인지 요구로 넘어감) 두 타임아웃의 합이 전달된 사본이 도착할 수 있는 가장 늦은 때다.
기본값이면 22 s 이고, 600 tx/s 에서 약 13,000개의 ID 다.

재구성(`ChangeOptions`) 때도 같은 값을 다시 준다.

## 깊이 1 동일성

깊이 1 에서는 `ProcessedMemory` 가 0 이고 풀은 원래대로 최근 1000개만 기억한다. 메시지 형식과 WAL 레코드는 바뀌지 않는다.

## 테스트

| 테스트 | 확인하는 것 |
|---|---|
| `TestPoolProcessedMemoryOffKeepsTheNewest` | 옵션이 0 이면 3000건을 처리한 뒤 최근 1000개만 남고, 가장 오래된 요청의 사본은 다시 받아들인다(원래 동작) |
| `TestPoolProcessedMemoryKeepsWhatIsRecent` | 옵션이 1분이면 방금 처리한 3000건을 모두 기억하고 사본을 거절한다 |
| `TestPoolProcessedMemoryForgetsWhatIsOld` | 기억 시간을 넘긴 것은 잊되 최근 1000개 아래로는 줄이지 않는다 |

## 게이트

`fix/processed-request-memory` (`13b97cf9`, `main` `adafcdb5` 위로 rebase 한 상태 = PR #14, #15 포함)에서 2026-12-04 실행.

| 게이트 | 결과 |
|---|---|
| `go build ./... && go vet ./...` | ok |
| `golangci-lint run ./...` | 0 issues |
| mockery 재생성 | drift 없음 |
| `go test -count 1 -race ./...` (internal, pkg, examples) | ok |
| `go test ./test/ -count=1` | ok 249.175s |
| `go test -race ./test/ -count=1` | ok 250.035s, DATA RACE 0 |

첫 게이트에서 lint(testifylint) 4건이 걸렸다(`require.True(errors.Is(...))` → `require.ErrorIs`). 고친 뒤 rebase 하고 전체 게이트를 처음부터
다시 돌렸고 위 표가 그 결과다. 이 브랜치의 트리가 병합 뒤 `main` 의 트리와 같으므로 이 게이트가 세 수정(#14, #15, 이 PR)을 합친 상태의 게이트다.

## Fabric 재측정

이미지 `fix`. [2차 측정 B3](../../results/2026-12-04-fabric-second/README.md).

피어 로그의 `Duplicate transaction found` 줄 수가 `fix` 이미지의 모든 셀에서 0 이다.

| 조건 | 수정 전 | 수정 뒤 |
|---|---|---|
| 느린 팔로워(편도 100 ms 추가), W=4, backlog 400 | 5,896 ~ 7,179 | 0, 0 (2회. 그중 1회는 팔로워가 탈락한 상태) |
| 팔로워 크래시와 재시작, W=4, backlog 400 | 182 | 0 |
| 팔로워 크래시와 재시작, W=4, 100 / 300 tx/s | 0 | 0 |
